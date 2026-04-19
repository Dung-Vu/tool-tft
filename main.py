from __future__ import annotations

import ctypes as _ctypes
try:
    _ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    try:
        _ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass

"""
TFT Bot V5 — Main Entry Point

Usage:
    python main.py                          # Default comp
    python main.py --comp comps/custom_comp.json # Custom comp

Hotkeys:
    ESC     — Kill the bot immediately
    SPACE   — Manual planning cycle
    F1      — Toggle AUTO MODE
    F2      — Toggle DEBUG OVERLAY
    F3      — Dump SNAPSHOT DIAGNOSTICS
    F4      — Toggle LCU API USAGE
    R       — Refresh/reroll shop (press D in game)
    F       — Buy XP (press F in game)
"""

import argparse
import ctypes as _ctypes
import logging
import os
import random
import time

try:
    _ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    try:
        _ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass

import cv2
import board as brd
import keyboard
import numpy as np
import winsound
from mss import mss

import config
import input_handler as inp
from item_data import ITEM_COMPONENTS, build_item_template_manifest
import overlay as ovl
import runtime_validation
import vision
from vision import THRESHOLD_ACCEPT_BUTTON
from analytics import AnalyticsLogger
from bot_types import GamePhase, UISnapshot
from game_state import GameStateMachine
from lcu_connector import LCUConnector
from data_fusion import DataFusionEngine

# Ensure logs directory exists before logging handlers are created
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
AUTO_PHASE_POLL_INTERVAL = 0.35
DEFAULT_CAPTURE_MODE = "auto"


def _wait_for_hotkey_release(key_name: str) -> None:
    while keyboard.is_pressed(key_name):
        time.sleep(0.01)


def main():
    parser = argparse.ArgumentParser(description="TFT OpenCV Bot V5")
    parser.add_argument("--comp", default=DEFAULT_COMP, help="Path to comp JSON config")
    parser.add_argument("--debug", action="store_true", help="Start with debug overlay ON")
    parser.add_argument("--diagnose", action="store_true", help="Capture one full snapshot, print diagnostics, save frame, then exit")
    parser.add_argument("--calibration-report", action="store_true", help="Capture one frame, print calibration summary, save preview, then exit")
    parser.add_argument("--dry-run", action="store_true", help="Run logic without sending mouse or keyboard input")
    parser.add_argument("--dry-run-quiet", action="store_true", help="Keep dry-run blocking enabled but suppress per-action prints")
    parser.add_argument(
        "--capture-mode",
        choices=("auto", "primary", "all"),
        default=DEFAULT_CAPTURE_MODE,
        help="How to choose the screen capture region",
    )
    args = parser.parse_args()

    logger.info("=" * 60)
    logger.info("  TFT Bot V5 — Auto Phase, Economy, and Positioning")
    logger.info("=" * 60)
    logger.info("")
    inp.set_dry_run(args.dry_run, verbose=not args.dry_run_quiet)
    logger.info(f"  Input mode: {'DRY-RUN' if inp.is_dry_run() else 'LIVE'}")
    logger.info(f"  Calibration: {'ACTIVE' if brd.has_calibration() else 'default built-in layout'}")
    calibration_status = brd.get_calibration_status()
    if calibration_status["active"] and calibration_status["missing_core_keys"]:
        logger.info(f"  Calibration core fallback keys: {calibration_status['missing_core_keys']}")

    try:
        comp = config.load_comp(args.comp)
        comp_library_dir = os.path.dirname(args.comp) or "comps"
        comp_library = config.load_comp_library(comp_library_dir)
        logger.info(f"  Comp: {comp['name']}")
        logger.info(f"  Champions: {comp['champions']}")
        logger.info(f"  Comp library: {[entry['name'] for entry in comp_library]}")
    except (FileNotFoundError, ValueError) as exc:
        logger.error(f"  Error loading comp: {exc}")
        return

    needs_champion_templates = not args.calibration_report or args.diagnose
    allowed_champion_names = {champion for entry in comp_library for champion in entry.get("champions", [])}
    champion_templates = (
        vision.load_champion_templates("assets/champions", allowed_names=allowed_champion_names)
        if needs_champion_templates
        else {}
    )
    if needs_champion_templates and not champion_templates:
        logger.warning("")
        logger.warning("  WARNING: No champion templates found!")
        logger.warning("  Run: python capture_champions.py")
        logger.warning("  Or:  python download_champions.py")
        logger.warning("")
        choice = input("  Continue anyway? (y/n): ").strip().lower()
        if choice != "y":
            return

    item_templates = vision.load_item_templates("assets/items/components")
    if item_templates:
        logger.info(f"  Loaded {len(item_templates)} item templates")
    missing_item_templates = vision.get_missing_item_template_names(item_templates)
    item_template_manifest = build_item_template_manifest(item_templates.keys())
    if missing_item_templates:
        logger.warning(f"  Missing item templates: {missing_item_templates}")
    logger.info(f"  Target coverage: {item_template_manifest['coverage_count']}/{len(ITEM_COMPONENTS)}")

    startup_warnings = runtime_validation.build_runtime_warnings(
        comp_library,
        champion_templates,
        item_templates,
    )
    if startup_warnings:
        logger.warning("")
        logger.warning("  Runtime warnings:")
        for warning in startup_warnings:
            logger.warning(f"    - {warning}")

    accept_template = None
    if os.path.exists("assets/accept.png"):
        accept_template = cv2.imread("assets/accept.png")
        logger.info("  Loaded accept button template")

    # Initialize LCU Connector + Data Fusion Engine
    lcu = LCUConnector.get_instance()
    lcu_connected = lcu.connect()
    if lcu_connected:
        logger.info("  LCU API: Connected")
    else:
        logger.info("  LCU API: Not connected (League client not running)")

    fusion = DataFusionEngine(lcu=lcu, vision_engine=vision)
    if not lcu_connected:
        logger.info("  Data Fusion: Vision-only mode (LCU unavailable)")
    else:
        logger.info("  Data Fusion: Hybrid mode (LCU + Vision)")

    analytics = AnalyticsLogger()
    game = GameStateMachine(
        comp,
        champion_templates,
        comp_library=comp_library,
        analytics_logger=analytics,
        data_fusion=fusion,
    )

    auto_mode = False
    debug_overlay = args.debug
    last_phase_poll = 0.0
    last_accept_check = 0.0
    last_shop_results = [None] * 5
    last_snapshot = UISnapshot()
    last_game_active = False

    logger.info("")
    logger.info("-" * 60)
    logger.info("  HOTKEYS:")
    logger.info("    SPACE  — Manual planning cycle")
    logger.info("    F1     — Toggle AUTO MODE")
    logger.info("    F2     — Toggle DEBUG OVERLAY")
    logger.info("    F3     — Dump SNAPSHOT DIAGNOSTICS")
    logger.info("    F4     — Toggle LCU API USAGE")
    logger.info("    R      — Reroll shop")
    logger.info("    F      — Buy XP")
    logger.info("    ESC    — Quit")
    logger.info("-" * 60)
    logger.info("")
    logger.info("  Ready! Auto mode reacts to planning rounds and stage transitions.")
    logger.info("")

    with mss() as sct:
        def resolve_capture_region() -> dict[str, int]:
            if args.capture_mode == "all":
                return dict(sct.monitors[0])

            if args.capture_mode == "auto":
                foreground_title = vision.get_foreground_window_title()
                window_rect = vision.get_foreground_window_rect()
                if foreground_title and window_rect and vision.is_probable_tft_window(foreground_title):
                    left, top, width, height = window_rect
                    return {
                        "left": left,
                        "top": top,
                        "width": width,
                        "height": height,
                    }

            return dict(sct.monitors[1])

        monitor = resolve_capture_region()
        monitor_warnings = runtime_validation.build_monitor_warnings(monitor)
        if monitor_warnings:
            logger.warning("")
            logger.warning("  Monitor warnings:")
            for warning in monitor_warnings:
                logger.warning(f"    - {warning}")

        def capture_snapshot(full: bool) -> tuple[np.ndarray, UISnapshot, tuple[int, int]]:
            nonlocal last_snapshot
            active_region = resolve_capture_region()
            try:
                screenshot = np.array(sct.grab(active_region))
            except Exception as e:
                logger.error(f"  Screenshot capture failed: {e}")
                # Fallback to primary monitor
                active_region = dict(sct.monitors[1])
                screenshot = np.array(sct.grab(active_region))
            frame_origin = (int(active_region["left"]), int(active_region["top"]))
            if full:
                snapshot = vision.capture_ui_snapshot(
                    screenshot,
                    champion_templates,
                    item_templates=item_templates,
                    previous_snapshot=last_snapshot,
                    frame_origin=frame_origin,
                )
            else:
                snapshot = vision.capture_core_snapshot(
                    screenshot,
                    previous_snapshot=last_snapshot,
                    frame_origin=frame_origin,
                )
            last_snapshot = snapshot
            return screenshot, snapshot, frame_origin

        def run_round(
            screenshot: np.ndarray,
            snapshot: UISnapshot,
            debug_label: str,
            frame_origin: tuple[int, int],
        ) -> None:
            nonlocal last_shop_results, last_game_active
            if not snapshot.in_game:
                foreground_window = vision.get_foreground_window_title()
                if foreground_window and not vision.is_probable_tft_window(foreground_window):
                    logger.warning(
                        "  No active TFT match detected. "
                        f"Foreground window is {foreground_window!r}; keep the TFT game client visible on the captured monitor."
                    )
                else:
                    logger.warning("  No active TFT match detected.")
                return

            last_game_active = True
            game.observe(snapshot)
            if inp.is_dry_run():
                inp.clear_action_log()
            last_shop_results = game.play_round(snapshot, lambda: capture_snapshot(full=True)[:2])

            debug_path = vision.save_debug_frame(screenshot, last_shop_results, debug_label, frame_origin=frame_origin)
            logger.info(f"  Debug saved: {debug_path}")
            logger.info(f"  Status: {game.get_status()}")
            if inp.is_dry_run():
                recent_actions = inp.get_action_log()[-8:]
                logger.info("  Planned actions:")
                if recent_actions:
                    for action in recent_actions:
                        logger.info(f"    - {action}")
                else:
                    logger.info("    - none")
            winsound.Beep(800, 150)

        def dump_diagnostics(
            screenshot: np.ndarray,
            snapshot: UISnapshot,
            label: str,
            frame_origin: tuple[int, int],
        ) -> None:
            diagnostic_report = vision.build_snapshot_diagnostics(
                screenshot,
                snapshot,
                champion_templates=champion_templates,
                item_templates=item_templates,
                frame_origin=frame_origin,
            )
            diagnostic_path = vision.save_snapshot_diagnostic_frame(screenshot, snapshot, label=label, frame_origin=frame_origin)
            diagnostic_json_path = vision.save_snapshot_diagnostic_json(diagnostic_report, label=label)
            logger.info("")
            logger.info("  Snapshot diagnostics:")
            logger.info("  " + vision.describe_snapshot(snapshot).replace("\n", "\n  "))
            logger.info("  -- detailed report --")
            logger.info("  " + vision.describe_snapshot_diagnostics(diagnostic_report).replace("\n", "\n  "))
            logger.info(f"  Diagnostic frame: {diagnostic_path}")
            logger.info(f"  Diagnostic json: {diagnostic_json_path}")
            if missing_item_templates:
                logger.warning(f"  Missing item templates: {missing_item_templates}")
            if inp.is_dry_run():
                recent_actions = inp.get_action_log()[-12:]
                logger.info("  Dry-run actions:")
                if recent_actions:
                    for action in recent_actions:
                        logger.info(f"    - {action}")
                else:
                    logger.info("    - none")
            logger.info("")

        def dump_calibration_report(
            screenshot: np.ndarray,
            label: str,
            frame_origin: tuple[int, int],
        ) -> None:
            calibration_path = vision.save_calibration_preview_frame(screenshot, label=label, frame_origin=frame_origin)
            logger.info("")
            logger.info("  Calibration report:")
            logger.info("  " + brd.describe_calibration().replace("\n", "\n  "))
            logger.info(f"  Calibration frame: {calibration_path}")
            logger.info("")

        if args.diagnose or args.calibration_report:
            screenshot, snapshot, frame_origin = capture_snapshot(full=True)
            if args.calibration_report:
                dump_calibration_report(screenshot, label="startup", frame_origin=frame_origin)
            if args.diagnose:
                dump_diagnostics(screenshot, snapshot, label="startup", frame_origin=frame_origin)
            return

        while True:
            current_time = time.time()

            if keyboard.is_pressed("esc"):
                logger.info("\n  Bot stopped.")
                if last_game_active:
                    game.report_game_end("manual_stop")
                if debug_overlay:
                    ovl.close_overlay()
                break

            if inp.check_session_limits():
                logger.warning("\n  Session limit reached. Bot pausing.")
                if last_game_active:
                    game.report_game_end("session_pause")
                    last_game_active = False
                if debug_overlay:
                    ovl.close_overlay()
                break_min = random.randint(5, 30)
                logger.warning(f"  Taking a {break_min} minute break...")
                time.sleep(break_min * 60)
                inp.reset_session()
                logger.info("  Session resumed!")

            if keyboard.is_pressed("f1"):
                _wait_for_hotkey_release("f1")
                auto_mode = not auto_mode
                status = "ON" if auto_mode else "OFF"
                logger.info(f"\n  [F1] Auto Mode: {status}")
                winsound.Beep(600 if auto_mode else 400, 150)

            if keyboard.is_pressed("f2"):
                _wait_for_hotkey_release("f2")
                debug_overlay = not debug_overlay
                status = "ON" if debug_overlay else "OFF"
                logger.info(f"\n  [F2] Debug Overlay: {status}")
                if not debug_overlay:
                    ovl.close_overlay()

            if keyboard.is_pressed("f3"):
                _wait_for_hotkey_release("f3")
                screenshot, snapshot, frame_origin = capture_snapshot(full=True)
                timestamp = int(time.time())
                dump_calibration_report(screenshot, label=f"hotkey_calibration_{timestamp}", frame_origin=frame_origin)
                dump_diagnostics(screenshot, snapshot, label=f"hotkey_{timestamp}", frame_origin=frame_origin)

            if keyboard.is_pressed("f4"):
                _wait_for_hotkey_release("f4")
                lcu_enabled = fusion.toggle_lcu()
                status = "ON" if lcu_enabled else "OFF"
                logger.info(f"\n  [F4] LCU API: {status}")
                winsound.Beep(700 if lcu_enabled else 500, 150)

            if keyboard.is_pressed("space"):
                _wait_for_hotkey_release("space")
                screenshot, snapshot, frame_origin = capture_snapshot(full=True)
                run_round(screenshot, snapshot, f"manual_round_{max(1, game.round_count)}", frame_origin)

            if keyboard.is_pressed("r"):
                _wait_for_hotkey_release("r")
                inp.refresh_shop()

            if keyboard.is_pressed("f"):
                _wait_for_hotkey_release("f")
                inp.buy_xp()

            if auto_mode and current_time - last_phase_poll >= AUTO_PHASE_POLL_INTERVAL:
                _core_screen, core_snapshot, _core_origin = capture_snapshot(full=False)
                last_phase_poll = current_time

                if last_game_active and not core_snapshot.in_game:
                    game.report_game_end("ui_lost")
                    inp.increment_game_count()
                    last_game_active = False
                elif last_game_active and core_snapshot.hp == 0:
                    game.report_game_end("hp_zero")
                    inp.increment_game_count()
                    last_game_active = False
                elif core_snapshot.in_game:
                    last_game_active = True

                if (
                    core_snapshot.phase != game.phase
                    or core_snapshot.round_key != game.last_round_key
                ):
                    timer_display = core_snapshot.timer if core_snapshot.timer >= 0 else "?"
                    stage_display = core_snapshot.stage or "?"
                    logger.info(
                        f"  Phase update: {core_snapshot.phase.value} | "
                        f"stage {stage_display} | timer {timer_display}"
                    )

                new_round = game.observe(core_snapshot)
                if new_round and core_snapshot.phase != GamePhase.CAROUSEL:
                    full_screen, full_snapshot, full_origin = capture_snapshot(full=True)
                    run_round(full_screen, full_snapshot, f"round_{game.round_count}", full_origin)

            if accept_template is not None and current_time - last_accept_check > 3:
                active_region = resolve_capture_region()
                try:
                    screenshot = np.array(sct.grab(active_region))
                except Exception as e:
                    logger.error(f"  Accept check screenshot failed: {e}")
                    active_region = dict(sct.monitors[1])
                    screenshot = np.array(sct.grab(active_region))
                found, rect = vision.find_template(screenshot, accept_template, threshold=THRESHOLD_ACCEPT_BUTTON)
                if found:
                    x, y, width, height = rect
                    center_x = active_region["left"] + x + width // 2
                    center_y = active_region["top"] + y + height // 2
                    logger.info(f"  Accept detected at ({center_x}, {center_y})")
                    winsound.Beep(1200, 300)
                    inp.click(center_x, center_y)
                    time.sleep(2)
                last_accept_check = current_time

            if debug_overlay:
                active_region = resolve_capture_region()
                try:
                    overlay_screen = np.array(sct.grab(active_region))
                except Exception as e:
                    # Skip overlay this frame if capture fails
                    continue
                gold = last_snapshot.gold if last_snapshot.gold >= 0 else -1
                frame = ovl.draw_overlay(
                    overlay_screen,
                    last_shop_results,
                    gold=gold,
                    snapshot=last_snapshot,
                    frame_origin=(int(active_region["left"]), int(active_region["top"])),
                )
                ovl.show_overlay(frame)

            time.sleep(0.05)


if __name__ == "__main__":
    main()
