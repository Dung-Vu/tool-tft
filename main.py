"""Main entry point for the TFT bot core loop."""

from __future__ import annotations

import argparse
import ctypes
import json
import logging
import os
import sys
import threading
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass

import board as brd
import keyboard
import numpy as np
import winsound
from mss import mss

import config
import input_handler as inp
import vision
from bot_types import GamePhase, UISnapshot
from game_state import GameStateMachine

os.makedirs("logs", exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler("logs/tft_bot.log", encoding="utf-8"),
        logging.StreamHandler(),
    ],
)
logger = logging.getLogger(__name__)


DEFAULT_COMP = "comps/custom_comp.json"
DEFAULT_BUY_RULES = "comps/buy_rules.json"
AUTO_PHASE_POLL_INTERVAL = 0.15    # was 0.35 — faster phase detection
REALTIME_SHOP_TICK_INTERVAL = 0.10  # was 0.60 — scan shop 6x more often
PLANNING_SNAPSHOT_MAX_AGE_SECONDS = 0.75
SHOP_REDRAW_MAX_WAIT = 0.12
SHOP_REDRAW_POLL_INTERVAL = 0.008
SHOP_REDRAW_MEAN_DIFF_THRESHOLD = 4.0
SHOP_REDRAW_CHANGED_RATIO_THRESHOLD = 0.025
DEFAULT_AUTO_START = True
DEFAULT_SHOP_OCR_ONLY = False
DEFAULT_FULL_MONITOR_CAPTURE = True


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="TFT Bot V5 - Core Version")
    parser.add_argument("--comp", default=DEFAULT_COMP, help="Path to comp JSON config")
    parser.add_argument(
        "--buy-rules",
        default=DEFAULT_BUY_RULES,
        help="Path to buy-rules JSON (hot-reload on file change, default: comps/buy_rules.json)",
    )
    parser.add_argument("--auto-start", dest="auto_start", action="store_true", default=DEFAULT_AUTO_START, help="Enable AUTO MODE immediately at startup")
    parser.add_argument("--no-auto-start", dest="auto_start", action="store_false", help="Disable AUTO MODE immediately at startup")
    parser.add_argument("--shop-ocr-only", dest="shop_ocr_only", action="store_true", default=DEFAULT_SHOP_OCR_ONLY, help="Detect shop champions with OCR only (no template fallback)")
    parser.add_argument("--no-shop-ocr-only", dest="shop_ocr_only", action="store_false", help="Use OCR+template shop detection")
    parser.add_argument("--full-monitor-capture", dest="full_monitor_capture", action="store_true", default=DEFAULT_FULL_MONITOR_CAPTURE, help="Capture monitor[1] instead of foreground window region")
    parser.add_argument("--no-full-monitor-capture", dest="full_monitor_capture", action="store_false", help="Capture only foreground TFT window region")
    parser.add_argument("--dry-run", action="store_true", help="Run logic without sending input")
    parser.add_argument("--no-positioning", action="store_true", help="Disable auto-positioning (skip board scan for faster buy)")
    return parser


def apply_runtime_options(args: argparse.Namespace) -> None:
    inp.set_dry_run(bool(args.dry_run))


def should_poll_phase(current_time: float, last_phase_poll: float) -> bool:
    return (current_time - last_phase_poll) >= AUTO_PHASE_POLL_INTERVAL


def should_run_realtime_shop_tick(
    current_time: float,
    last_realtime_shop_tick: float,
    latest_snapshot: UISnapshot,
    max_snapshot_age: float = PLANNING_SNAPSHOT_MAX_AGE_SECONDS,
) -> bool:
    if (current_time - last_realtime_shop_tick) < REALTIME_SHOP_TICK_INTERVAL:
        return False
    if not latest_snapshot.in_game or not latest_snapshot.is_planning():
        return False
    if latest_snapshot.screen_timestamp <= 0:
        return False
    snapshot_age = max(0.0, current_time - latest_snapshot.screen_timestamp)
    return snapshot_age <= max_snapshot_age


def compute_shop_capture_region(active_region: dict[str, int]) -> tuple[dict[str, int], tuple[int, int]]:
    first_slot = brd.SHOP_SLOTS[0]
    last_slot = brd.SHOP_SLOTS[4]
    shop_left = int(first_slot[0] - 90)
    shop_top = int(first_slot[1] - 80)
    shop_width = int((last_slot[0] - first_slot[0]) + 180)
    shop_height = 160
    absolute_left = int(active_region["left"] + shop_left)
    absolute_top = int(active_region["top"] + shop_top)
    return (
        {
            "left": absolute_left,
            "top": absolute_top,
            "width": shop_width,
            "height": shop_height,
        },
        (absolute_left, absolute_top),
    )


def create_ocr_reader():
    try:
        import easyocr

        return easyocr.Reader(["en"], gpu=False, verbose=False)
    except Exception as exc:
        logger.warning("  EasyOCR disabled: %s", exc)
        return None


class OCRReaderProvider:
    def __init__(self, enabled: bool = True, autostart: bool = True, loader=create_ocr_reader) -> None:
        self.enabled = bool(enabled)
        self._loader = loader
        self._reader = None
        self._loading = False
        self._failed = False
        self._lock = threading.Lock()
        self._thread: threading.Thread | None = None
        if self.enabled and autostart:
            self.start()

    def start(self) -> None:
        with self._lock:
            if not self.enabled or self._reader is not None or self._loading or self._failed:
                return
            self._loading = True
            self._thread = threading.Thread(target=self._load_reader, daemon=True, name="easyocr-loader")
            self._thread.start()
        logger.info("  EasyOCR loading in background")

    def _load_reader(self) -> None:
        reader = self._loader()
        with self._lock:
            self._reader = reader
            self._loading = False
            self._failed = reader is None
        if reader is not None:
            logger.info("  EasyOCR ready")

    def get(self):
        if not self.enabled:
            return None
        with self._lock:
            reader = self._reader
            should_start = reader is None and not self._loading and not self._failed
        if should_start:
            self.start()
        return reader

    def is_ready(self) -> bool:
        with self._lock:
            return self._reader is not None

    def wait(self, timeout: float | None = None):
        thread = self._thread
        if thread is not None:
            thread.join(timeout=timeout)
        return self.get()


def _wait_for_hotkey_release(key_name: str) -> None:
    while keyboard.is_pressed(key_name):
        time.sleep(0.01)


def main():
    parser = build_arg_parser()
    args = parser.parse_args()
    apply_runtime_options(args)

    logger.info("=" * 60)
    logger.info("  TFT Bot V5 - Manual Buy Mode")
    logger.info("=" * 60)
    logger.info(f"  Input: {'DRY-RUN' if inp.is_dry_run() else 'LIVE'} | Calibration: {'ACTIVE' if brd.has_calibration() else 'default'}")
    logger.info(f"  Shop: {'OCR-only' if args.shop_ocr_only else 'OCR+Template'} | Capture: {'FULL MONITOR' if args.full_monitor_capture else 'WINDOW'}")
    logger.info(f"  Positioning: {not args.no_positioning} | Speed: {'FAST' if args.no_positioning else 'normal'}")
    resolution_warning = brd.get_uncalibrated_resolution_warning()
    if resolution_warning:
        logger.warning("  %s", resolution_warning)

    buy_rules_path = args.buy_rules.strip()
    buy_rules_disabled = buy_rules_path.lower() in {"none", "off", "disable"}
    buy_rules_signature: tuple[int, int] | None = None

    champion_templates = vision.load_champion_templates("assets/champions")
    ocr_reader_provider = OCRReaderProvider(enabled=True, autostart=True)

    auto_positioning = not args.no_positioning

    comp = config.load_comp(args.comp)
    game = GameStateMachine(comp)

    def log_active_buy_targets(prefix: str = "Buy targets") -> None:
        targets = ", ".join(game.buy_priority[:12]) if game.buy_priority else "none"
        logger.info(f"  {prefix}: {targets}")

    def maybe_reload_buy_rules(force: bool = False) -> None:
        nonlocal buy_rules_signature
        if not buy_rules_path or buy_rules_disabled:
            return

        if not os.path.exists(buy_rules_path):
            if buy_rules_signature is not None:
                game.configure_buy_rules(None)
                buy_rules_signature = None
                log_active_buy_targets("Buy rules missing, fallback targets")
            return

        try:
            file_stat = os.stat(buy_rules_path)
            current_signature = (file_stat.st_mtime_ns, file_stat.st_size)
        except OSError:
            return

        if not force and buy_rules_signature == current_signature:
            return

        try:
            buy_rules = config.load_buy_rules(buy_rules_path)
        except (FileNotFoundError, ValueError, json.JSONDecodeError):
            return

        game.configure_buy_rules(buy_rules)
        buy_rules_signature = current_signature
        log_active_buy_targets("Buy targets reloaded" if not force else "Buy targets")

    maybe_reload_buy_rules(force=True)

    auto_mode = bool(args.auto_start)
    last_phase_poll = 0.0
    last_realtime_shop_tick = 0.0
    last_snapshot = UISnapshot()
    last_game_active = False

    if auto_mode:
        logger.info("  AUTO MODE: ON")
    else:
        logger.info("  Ready! Press F1 to start.")

    with mss() as sct:
        def resolve_capture_region() -> dict[str, int] | None:
            if args.full_monitor_capture:
                return dict(sct.monitors[1])
            foreground_title = vision.get_foreground_window_title()
            window_rect = vision.get_foreground_window_rect()
            if foreground_title and window_rect and vision.is_probable_tft_window(foreground_title):
                left, top, width, height = window_rect
                return {"left": left, "top": top, "width": width, "height": height}
            return None

        def resolve_shop_capture_region(active_region: dict[str, int]) -> tuple[dict[str, int], tuple[int, int]]:
            return compute_shop_capture_region(active_region)

        def shop_frame_changed(previous_frame: np.ndarray, current_frame: np.ndarray) -> bool:
            if previous_frame.size == 0 or current_frame.size == 0:
                return True
            if previous_frame.shape[:2] != current_frame.shape[:2]:
                return True

            previous_view = previous_frame[::2, ::2, :3].astype(np.int16)
            current_view = current_frame[::2, ::2, :3].astype(np.int16)
            per_pixel_diff = np.max(np.abs(current_view - previous_view), axis=2)
            mean_diff = float(np.mean(per_pixel_diff))
            changed_ratio = float(np.count_nonzero(per_pixel_diff >= 18)) / float(per_pixel_diff.size)
            return (
                mean_diff >= SHOP_REDRAW_MEAN_DIFF_THRESHOLD
                or changed_ratio >= SHOP_REDRAW_CHANGED_RATIO_THRESHOLD
            )

        def capture_snapshot(mode: str, *, async_shop_ocr: bool = True) -> tuple[np.ndarray, UISnapshot, tuple[int, int]]:
            nonlocal last_snapshot
            started_at = time.perf_counter()
            active_region = resolve_capture_region()
            if active_region is None:
                idle_snapshot = UISnapshot(phase=GamePhase.IDLE, in_game=False, screen_timestamp=time.time())
                last_snapshot = idle_snapshot
                return np.zeros((10, 10, 3), dtype=np.uint8), idle_snapshot, (0, 0)

            capture_region = dict(active_region)
            if mode == "shop":
                capture_region, frame_origin = resolve_shop_capture_region(active_region)
            elif args.full_monitor_capture:
                frame_origin = (0, 0)
            else:
                frame_origin = (int(active_region["left"]), int(active_region["top"]))

            try:
                screenshot = np.array(sct.grab(capture_region))
            except Exception as e:
                logger.error(f"  Screenshot capture failed: {e}")
                idle_snapshot = UISnapshot(phase=GamePhase.IDLE, in_game=False, screen_timestamp=time.time())
                last_snapshot = idle_snapshot
                return np.zeros((10, 10, 3), dtype=np.uint8), idle_snapshot, (0, 0)
            if mode == "full":
                ocr_reader = ocr_reader_provider.get()
                snapshot = vision.capture_ui_snapshot(
                    screenshot,
                    champion_templates,
                    previous_snapshot=last_snapshot,
                    frame_origin=frame_origin,
                    ocr_reader=ocr_reader,
                    shop_ocr_only=args.shop_ocr_only,
                    include_bench=True,
                    include_board=auto_positioning,
                    buy_targets=game.buy_targets,
                    buy_priority=game.buy_priority,
                )
            elif mode == "shop":
                ocr_reader = ocr_reader_provider.get()
                snapshot = vision.capture_shop_snapshot(
                    screenshot,
                    champion_templates,
                    previous_snapshot=last_snapshot,
                    frame_origin=frame_origin,
                    ocr_reader=ocr_reader,
                    shop_ocr_only=args.shop_ocr_only,
                    buy_targets=game.buy_targets,
                    buy_priority=game.buy_priority,
                    include_gold=False,
                    async_ocr=async_shop_ocr,
                )
            else:
                snapshot = vision.capture_core_snapshot(
                    screenshot,
                    previous_snapshot=last_snapshot,
                    frame_origin=frame_origin,
                )
            last_snapshot = snapshot
            elapsed_ms = (time.perf_counter() - started_at) * 1000.0
            threshold_ms = {"core": 60.0, "shop": 110.0, "full": 180.0}.get(mode, 100.0)
            if elapsed_ms >= threshold_ms:
                logger.info("  [PERF] capture_%s %.1fms", mode, elapsed_ms)
            return screenshot, snapshot, frame_origin

        def run_round(snapshot: UISnapshot) -> None:
            nonlocal last_game_active
            maybe_reload_buy_rules()
            if not snapshot.in_game:
                return

            last_game_active = True
            game.observe(snapshot)
            game.play_round(
                snapshot,
                lambda: capture_snapshot(mode="shop")[:2],
                lambda: capture_snapshot(mode="full")[:2],
                auto_positioning=auto_positioning,
            )
            if inp.is_dry_run():
                recent_actions = inp.get_action_log()[-8:]
                logger.info("  Planned actions:")
                for action in recent_actions:
                    logger.info(f"    - {action}")
            winsound.Beep(800, 150)

        def run_manual_refresh_tick() -> None:
            nonlocal last_game_active, last_phase_poll, last_realtime_shop_tick
            started_at = time.perf_counter()
            maybe_reload_buy_rules()

            pre_refresh_screen, _pre_refresh_snapshot, _pre_refresh_origin = capture_snapshot(mode="shop")
            inp.refresh_shop()
            redraw_started_at = time.perf_counter()

            shop_snapshot = last_snapshot
            while True:
                _shop_screen, shop_snapshot, _shop_origin = capture_snapshot(mode="shop")
                if shop_frame_changed(pre_refresh_screen, _shop_screen):
                    break
                if (time.perf_counter() - redraw_started_at) >= SHOP_REDRAW_MAX_WAIT:
                    break
                time.sleep(SHOP_REDRAW_POLL_INTERVAL)

            if shop_snapshot.in_game and shop_snapshot.is_planning():
                last_game_active = True
                game.run_realtime_shop_tick(shop_snapshot)

            now = time.time()
            last_phase_poll = now
            last_realtime_shop_tick = now
            elapsed_ms = (time.perf_counter() - started_at) * 1000.0
            logger.info("  [PERF] manual_refresh_tick %.1fms", elapsed_ms)

        while True:
            current_time = time.time()

            if keyboard.is_pressed("esc"):
                logger.info("\n  Bot stopped.")
                break

            if keyboard.is_pressed("f1"):
                _wait_for_hotkey_release("f1")
                auto_mode = not auto_mode
                status = "ON" if auto_mode else "OFF"
                logger.info(f"\n  [F1] Auto Mode: {status}")
                winsound.Beep(600 if auto_mode else 400, 150)

            if keyboard.is_pressed("space"):
                _wait_for_hotkey_release("space")
                _core_screen, snapshot, _frame_origin = capture_snapshot(mode="core")
                run_round(snapshot)

            if keyboard.is_pressed("d"):
                _wait_for_hotkey_release("d")
                run_manual_refresh_tick()

            if keyboard.is_pressed("f"):
                _wait_for_hotkey_release("f")
                inp.buy_xp()

            if keyboard.is_pressed("b"):
                _wait_for_hotkey_release("b")
                game.toggle_auto_buy()
                winsound.Beep(700, 150)

            if auto_mode and should_poll_phase(current_time, last_phase_poll):
                _core_screen, core_snapshot, _core_origin = capture_snapshot(mode="core")
                last_phase_poll = current_time

                if last_game_active and not core_snapshot.in_game:
                    logger.info("  Game ended (UI lost)")
                    last_game_active = False
                elif last_game_active and core_snapshot.hp == 0:
                    logger.info("  Game ended (HP zero)")
                    last_game_active = False
                elif core_snapshot.in_game:
                    last_game_active = True

                if core_snapshot.phase != game.phase:
                    if core_snapshot.phase == GamePhase.PLANNING:
                        logger.info("  [PLANNING]")
                    elif core_snapshot.phase == GamePhase.COMBAT:
                        logger.info("  [COMBAT]")

                new_round = game.observe(core_snapshot)
                if new_round and core_snapshot.phase != GamePhase.CAROUSEL:
                    run_round(core_snapshot)
                    last_realtime_shop_tick = time.time()

            current_time = time.time()
            if auto_mode and should_run_realtime_shop_tick(current_time, last_realtime_shop_tick, last_snapshot):
                realtime_started_at = time.perf_counter()
                maybe_reload_buy_rules()
                _realtime_screen, realtime_snapshot, _realtime_origin = capture_snapshot(mode="shop")
                game.run_realtime_shop_tick(realtime_snapshot)
                last_realtime_shop_tick = current_time
                realtime_elapsed_ms = (time.perf_counter() - realtime_started_at) * 1000.0
                if any(realtime_snapshot.shop) or realtime_elapsed_ms >= 250.0:
                    logger.info("  [PERF] realtime_shop_tick %.1fms", realtime_elapsed_ms)

            time.sleep(0.02)  # was 0.05 — tighter loop for faster hotkey response


if __name__ == "__main__":
    main()
