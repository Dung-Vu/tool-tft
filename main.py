"""
TFT Bot V3 — Main Entry Point

Usage:
    python main.py                          # Default comp
    python main.py --comp comps/custom.json # Custom comp

Hotkeys:
    ESC     — Kill the bot immediately
    SPACE   — Manual: scan shop + buy + position (single round)
    F1      — Toggle AUTO MODE (scans every 2s automatically)
    F2      — Toggle DEBUG OVERLAY (shows what bot sees)
    R       — Refresh/reroll shop (press D in game)
    F       — Buy XP (press F in game)
"""

import argparse
import time
import random
import os
import keyboard
import winsound
import numpy as np
from mss import mss

import vision
import config
import input_handler as inp
import overlay as ovl
from game_state import GameStateMachine, GamePhase


DEFAULT_COMP = "comps/custom_comp.json"
AUTO_SCAN_INTERVAL = 2.0  # seconds between auto-scans


def main():
    parser = argparse.ArgumentParser(description="TFT OpenCV Bot V3")
    parser.add_argument("--comp", default=DEFAULT_COMP, help="Path to comp JSON config")
    parser.add_argument("--debug", action="store_true", help="Start with debug overlay ON")
    args = parser.parse_args()

    print("=" * 60)
    print("  TFT Bot V3 — Auto-Buy & Auto-Comp")
    print("=" * 60)
    print()

    # Load comp config
    try:
        comp = config.load_comp(args.comp)
        print(f"  Comp: {comp['name']}")
        print(f"  Champions: {comp['champions']}")
    except (FileNotFoundError, ValueError) as e:
        print(f"  Error loading comp: {e}")
        return

    # Load champion templates
    champion_templates = vision.load_champion_templates("assets/champions")

    if not champion_templates:
        print()
        print("  WARNING: No champion templates found!")
        print("  Run: python capture_champions.py")
        print("  Or:  python download_champions.py")
        print()
        choice = input("  Continue anyway? (y/n): ").strip().lower()
        if choice != "y":
            return

    # Load accept button template
    accept_template = None
    if os.path.exists("assets/accept.png"):
        accept_template = vision.cv2.imread("assets/accept.png")
        print("  Loaded accept button template")

    # Initialize state machine
    game = GameStateMachine(comp, champion_templates)

    # State toggles
    auto_mode = False
    debug_overlay = args.debug
    last_auto_scan = 0
    last_accept_check = 0
    last_shop_results = [None] * 5

    print()
    print("-" * 60)
    print("  HOTKEYS:")
    print("    SPACE  — Scan shop + Buy + Position")
    print("    F1     — Toggle AUTO MODE")
    print("    F2     — Toggle DEBUG OVERLAY")
    print("    R      — Reroll shop")
    print("    F      — Buy XP")
    print("    ESC    — Quit")
    print("-" * 60)
    print()
    print("  Ready! Press SPACE to scan, or F1 for auto mode.")
    print()

    with mss() as sct:
        monitor = sct.monitors[1]

        while True:
            current_time = time.time()

            # === KILLSWITCH ===
            if keyboard.is_pressed("esc"):
                print("\n  Bot stopped.")
                if debug_overlay:
                    ovl.close_overlay()
                break

            # === SESSION LIMIT CHECK ===
            if inp.check_session_limits():
                print("\n  Session limit reached. Bot pausing.")
                if debug_overlay:
                    ovl.close_overlay()
                # Random break duration: 5-30 minutes
                break_min = random.randint(5, 30)
                print(f"  Taking a {break_min} minute break...")
                time.sleep(break_min * 60)
                inp.reset_session()
                print("  Session resumed!")

            # === F1: Toggle Auto Mode ===
            if keyboard.is_pressed("f1"):
                while keyboard.is_pressed("f1"):
                    pass  # Debounce
                auto_mode = not auto_mode
                status = "ON" if auto_mode else "OFF"
                print(f"\n  [F1] Auto Mode: {status}")
                winsound.Beep(600 if auto_mode else 400, 150)

            # === F2: Toggle Debug Overlay ===
            if keyboard.is_pressed("f2"):
                while keyboard.is_pressed("f2"):
                    pass
                debug_overlay = not debug_overlay
                status = "ON" if debug_overlay else "OFF"
                print(f"\n  [F2] Debug Overlay: {status}")
                if not debug_overlay:
                    ovl.close_overlay()

            # === SPACE: Manual scan ===
            if keyboard.is_pressed("space"):
                while keyboard.is_pressed("space"):
                    pass
                screenshot = np.array(sct.grab(monitor))
                last_shop_results = _do_round(game, screenshot, champion_templates)

            # === R: Reroll ===
            if keyboard.is_pressed("r"):
                while keyboard.is_pressed("r"):
                    pass
                inp.refresh_shop()

            # === F: Buy XP ===
            if keyboard.is_pressed("f"):
                while keyboard.is_pressed("f"):
                    pass
                inp.buy_xp()

            # === AUTO MODE: periodic scanning ===
            if auto_mode and current_time - last_auto_scan > AUTO_SCAN_INTERVAL:
                screenshot = np.array(sct.grab(monitor))
                last_shop_results = _do_round(game, screenshot, champion_templates)
                last_auto_scan = current_time

            # === ACCEPT BUTTON CHECK ===
            if accept_template is not None and current_time - last_accept_check > 3:
                screenshot = np.array(sct.grab(monitor))
                found, rect = vision.find_template(screenshot, accept_template, threshold=0.8)
                if found:
                    x, y, w, h = rect
                    cx, cy = x + w // 2, y + h // 2
                    print(f"  Accept detected at ({cx}, {cy})!")
                    winsound.Beep(1200, 300)
                    inp.click(cx, cy)
                    time.sleep(2)
                last_accept_check = current_time

            # === DEBUG OVERLAY ===
            if debug_overlay:
                screenshot = np.array(sct.grab(monitor))
                frame = ovl.draw_overlay(screenshot, last_shop_results)
                ovl.show_overlay(frame)

            time.sleep(0.05)  # ~20 ticks/sec


def _do_round(game: GameStateMachine, screenshot: np.ndarray, templates: dict) -> list:
    """Execute one shopping + positioning round with auto-reroll."""
    print("\n  Scanning shop...")
    game.start_round()
    game.update(screenshot)

    # Get shop results for overlay
    shop_results = vision.read_shop(screenshot, templates)

    # Auto-reroll logic: if comp specifies reroll_at_level and we have gold
    reroll_level = game.comp.get("reroll_at_level", 0)
    max_rerolls = 5  # Safety limit per round

    if reroll_level > 0 and game.gold > 4:
        reroll_count = 0
        while game.gold > 4 and reroll_count < max_rerolls:
            # Check if we still need champions
            needed = [c for c in game.buy_priority
                      if game.copies_owned.get(c, 0) < 9]  # <9 = not 3-star
            if not needed:
                print("  All champions maxed! Stopping reroll.")
                break

            inp.refresh_shop()
            time.sleep(0.5)

            # Re-scan after reroll
            new_screenshot = np.array(mss().grab(mss().monitors[1]))
            game.phase = GamePhase.SHOPPING
            game.update(new_screenshot)
            shop_results = vision.read_shop(new_screenshot, templates)

            reroll_count += 1
            game.gold -= 2  # Approximate gold tracking
            print(f"  Auto-reroll #{reroll_count} (est. gold: {game.gold}g)")

    # Scan bench via vision
    bench_contents = vision.read_bench(screenshot, templates)
    bench_found = [c for c in bench_contents if c]
    if bench_found:
        print(f"  Bench (vision): {bench_found}")

    # Save debug frame
    debug_path = vision.save_debug_frame(screenshot, shop_results, f"round_{game.round_count}")
    print(f"  Debug saved: {debug_path}")
    print(f"  Status: {game.get_status()}")

    winsound.Beep(800, 150)
    return shop_results


if __name__ == "__main__":
    main()
