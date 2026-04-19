"""
TFT Bot V5 — Main Entry Point (Core Version)

Core features only: Auto buy champions, roll, positioning.

Usage:
    python main.py                          # Default comp + auto buy-rules (comps/buy_rules.json)
    python main.py --comp comps/kaisa_fast8.json  # Custom comp
    python main.py --no-auto-start         # Disable AUTO MODE at startup
    python main.py --no-shop-ocr-only      # Disable OCR-only shop mode
    python main.py --no-full-monitor-capture  # Disable full-monitor capture

Hotkeys:
    ESC     — Quit bot
    SPACE   — Manual planning cycle
    F1      — Toggle AUTO MODE
    R       — Reroll shop (press D in game)
    F       — Buy XP (press F in game)
"""

from __future__ import annotations

import argparse
import ctypes
import logging
import os
import time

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

# Ensure logs directory exists
os.makedirs("logs", exist_ok=True)

# Configure logging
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
AUTO_PHASE_POLL_INTERVAL = 0.35
REALTIME_SHOP_TICK_INTERVAL = 0.8
DEFAULT_AUTO_START = True
DEFAULT_SHOP_OCR_ONLY = True
DEFAULT_FULL_MONITOR_CAPTURE = True


def _wait_for_hotkey_release(key_name: str) -> None:
    while keyboard.is_pressed(key_name):
        time.sleep(0.01)


def main():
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
    args = parser.parse_args()

    logger.info("=" * 60)
    logger.info("  TFT Bot V5 - Manual Buy Mode")
    logger.info("=" * 60)
    logger.info(f"  Input: {'DRY-RUN' if inp.is_dry_run() else 'LIVE'} | Calibration: {'ACTIVE' if brd.has_calibration() else 'default'}")
    logger.info(f"  Shop: {'OCR-only' if args.shop_ocr_only else 'OCR+Template'} | Capture: {'FULL MONITOR' if args.full_monitor_capture else 'WINDOW'}")
    logger.info(f"  Positioning: {not args.no_positioning} | Speed: {'FAST' if args.no_positioning else 'normal'}")
    logger.info("")

    # Load buy rules
    buy_rules_path = args.buy_rules.strip()
    buy_rules_disabled = buy_rules_path.lower() in {"none", "off", "disable"}
    buy_rules_mtime: float | None = None

    # Load templates and OCR
    champion_templates = vision.load_champion_templates("assets/champions")
    item_templates = vision.load_item_templates("assets/items/components")
    ocr_reader = None
    try:
        import easyocr
        ocr_reader = easyocr.Reader(['en'], gpu=False, verbose=False)
    except ImportError:
        pass

    auto_positioning = not args.no_positioning

    # Initialize game state machine
    comp = {"name": "manual", "champions": [], "carry": ""}
    game = GameStateMachine(comp, champion_templates, comp_library=[])

    def maybe_reload_buy_rules(force: bool = False) -> None:
        nonlocal buy_rules_mtime
        if not buy_rules_path or buy_rules_disabled:
            return

        if not os.path.exists(buy_rules_path):
            if buy_rules_mtime is not None:
                game.configure_buy_rules(None)
                buy_rules_mtime = None
            return

        try:
            current_mtime = os.path.getmtime(buy_rules_path)
        except OSError:
            return

        if not force and buy_rules_mtime is not None and current_mtime <= buy_rules_mtime:
            return

        try:
            buy_rules = config.load_buy_rules(buy_rules_path)
        except (FileNotFoundError, ValueError, json.JSONDecodeError):
            return

        game.configure_buy_rules(buy_rules)
        buy_rules_mtime = current_mtime
        if force:
            logger.info(f"  Buy targets: {', '.join(game.buy_priority[:8])}")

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
    logger.info("")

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

        def capture_snapshot(full: bool, lightweight: bool = False) -> tuple[np.ndarray, UISnapshot, tuple[int, int]]:
            nonlocal last_snapshot
            active_region = resolve_capture_region()
            if active_region is None:
                idle_snapshot = UISnapshot(phase=GamePhase.IDLE, in_game=False, screen_timestamp=time.time())
                last_snapshot = idle_snapshot
                return np.zeros((10, 10, 3), dtype=np.uint8), idle_snapshot, (0, 0)
            try:
                screenshot = np.array(sct.grab(active_region))
            except Exception as e:
                logger.error(f"  Screenshot capture failed: {e}")
                idle_snapshot = UISnapshot(phase=GamePhase.IDLE, in_game=False, screen_timestamp=time.time())
                last_snapshot = idle_snapshot
                return np.zeros((10, 10, 3), dtype=np.uint8), idle_snapshot, (0, 0)
            # Important: when capturing a full monitor, calibration coords are expected
            # to be local to that captured frame (same as test_shop_buy.py), so keep origin at (0, 0).
            if args.full_monitor_capture:
                frame_origin = (0, 0)
            else:
                frame_origin = (int(active_region["left"]), int(active_region["top"]))
            if full:
                snapshot = vision.capture_ui_snapshot(
                    screenshot,
                    champion_templates,
                    item_templates=item_templates,
                    previous_snapshot=last_snapshot,
                    frame_origin=frame_origin,
                    ocr_reader=ocr_reader,
                    shop_ocr_only=args.shop_ocr_only,
                    include_bench=True,
                    include_board=auto_positioning,  # Only scan board if positioning enabled
                    buy_targets=game.buy_targets,  # Pass buy_targets for FAST filtering
                )
            else:
                snapshot = vision.capture_core_snapshot(
                    screenshot,
                    previous_snapshot=last_snapshot,
                    frame_origin=frame_origin,
                )
            last_snapshot = snapshot
            return screenshot, snapshot, frame_origin

        def run_round(screenshot: np.ndarray, snapshot: UISnapshot, debug_label: str, frame_origin: tuple[int, int]) -> None:
            nonlocal last_game_active
            maybe_reload_buy_rules()
            if not snapshot.in_game:
                return

            last_game_active = True
            game.observe(snapshot)
            
            game.play_round(snapshot, lambda: capture_snapshot(full=True)[:2], auto_positioning=auto_positioning)
            
            if inp.is_dry_run():
                recent_actions = inp.get_action_log()[-8:]
                logger.info("  Planned actions:")
                for action in recent_actions:
                    logger.info(f"    - {action}")
            
            winsound.Beep(800, 150)

        # Main loop
        while True:
            current_time = time.time()

            # Quit
            if keyboard.is_pressed("esc"):
                logger.info("\n  Bot stopped.")
                break

            # Toggle auto mode
            if keyboard.is_pressed("f1"):
                _wait_for_hotkey_release("f1")
                auto_mode = not auto_mode
                status = "ON" if auto_mode else "OFF"
                logger.info(f"\n  [F1] Auto Mode: {status}")
                winsound.Beep(600 if auto_mode else 400, 150)

            # Manual planning cycle
            if keyboard.is_pressed("space"):
                _wait_for_hotkey_release("space")
                screenshot, snapshot, frame_origin = capture_snapshot(full=True)
                run_round(screenshot, snapshot, f"manual_round_{max(1, game.round_count)}", frame_origin)

            # Reroll
            if keyboard.is_pressed("r"):
                _wait_for_hotkey_release("r")
                inp.refresh_shop()

            # Buy XP
            if keyboard.is_pressed("f"):
                _wait_for_hotkey_release("f")
                inp.buy_xp()

            # Auto phase polling
            if auto_mode and current_time - last_phase_poll >= AUTO_PHASE_POLL_INTERVAL:
                _core_screen, core_snapshot, _core_origin = capture_snapshot(full=False)
                last_phase_poll = current_time

                # Game end detection
                if last_game_active and not core_snapshot.in_game:
                    logger.info("  Game ended (UI lost)")
                    inp.increment_game_count()
                    last_game_active = False
                elif last_game_active and core_snapshot.hp == 0:
                    logger.info("  Game ended (HP zero)")
                    inp.increment_game_count()
                    last_game_active = False
                elif core_snapshot.in_game:
                    last_game_active = True

                # Phase/round change detection
                if core_snapshot.phase != game.phase:
                    if core_snapshot.phase == GamePhase.PLANNING:
                        logger.info("  [PLANNING]")
                    elif core_snapshot.phase == GamePhase.COMBAT:
                        logger.info("  [COMBAT]")

                new_round = game.observe(core_snapshot)
                if new_round and core_snapshot.phase != GamePhase.CAROUSEL:
                    full_screen, full_snapshot, full_origin = capture_snapshot(full=True)
                    run_round(full_screen, full_snapshot, f"round_{game.round_count}", full_origin)
                elif (
                    core_snapshot.in_game
                    and core_snapshot.is_planning()
                    and core_snapshot.phase != GamePhase.CAROUSEL
                    and (current_time - last_realtime_shop_tick) >= REALTIME_SHOP_TICK_INTERVAL
                ):
                    maybe_reload_buy_rules()
                    _realtime_screen, realtime_snapshot, _realtime_origin = capture_snapshot(full=True, lightweight=True)
                    game.run_realtime_shop_tick(realtime_snapshot)
                    last_realtime_shop_tick = current_time

            # REMOVED: Accept button detection not needed for core functionality
            time.sleep(0.05)


if __name__ == "__main__":
    main()
