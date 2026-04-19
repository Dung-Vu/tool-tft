"""
TFT Bot — Interactive Calibration Tool

Run this to recalibrate ALL UI regions (gold, level, stage, timer, etc.)
to match your current TFT game window.

Usage:
    python capture_calibration.py
"""

import cv2
import keyboard
import os
import time
import json
import numpy as np
from mss import mss

import board as brd

OUTPUT_FILE = "calibration.json"


def _region_around(point, half_w, half_h):
    """Create region [x, y, w, h] centered at point."""
    x = max(0, point[0] - half_w)
    y = max(0, point[1] - half_h)
    return (x, y, half_w * 2, half_h * 2)


def main():
    print("=" * 60)
    print(" TFT Calibration Tool")
    print("=" * 60)
    print()
    print("Huong dan:")
    print("  1. Mo TFT game o che do Borderless Windowed 1920x1080")
    print("  2. Vao mot tran de cac UI elements hien ra")
    print("  3. Nhan SPACE de capture frame moi")
    print("  4. Nhan 1-6 de chon region, W/A/S/D de di chuyen")
    print("  5. Nhan ENTER de xac nhan, ESC de luu va thoat")
    print()

    with mss() as sct:
        monitor = sct.monitors[1]
        screenshot = np.array(sct.grab(monitor))
        frame = cv2.cvtColor(screenshot, cv2.COLOR_BGRA2BGR)

        adjusting = {
            "gold": list(brd.GOLD_REGION),
            "level": list(brd.LEVEL_REGION),
            "stage": list(brd.STAGE_REGION),
            "timer": list(brd.ROUND_TIMER_REGION),
            "hp": list(brd.HP_REGION),
            "carousel": list(brd.CAROUSEL_CENTER_REGION),
        }

        region_keys = ["gold", "level", "stage", "timer", "hp", "carousel"]
        active_region = 0

        while True:
            key = cv2.waitKey(50) & 0xFF

            if key == 27 or keyboard.is_pressed("esc"):
                break
            elif key == 13:  # Enter - confirm
                pass
            elif key == 49:  # 1
                active_region = 0
            elif key == 50:  # 2
                active_region = 1
            elif key == 51:  # 3
                active_region = 2
            elif key == 52:  # 4
                active_region = 3
            elif key == 53:  # 5
                active_region = 4
            elif key == 54:  # 6
                active_region = 5
            elif key in (87, 119):  # W
                adjusting[region_keys[active_region]][1] -= 2
            elif key in (83, 115):  # S
                adjusting[region_keys[active_region]][1] += 2
            elif key in (65, 97):  # A
                adjusting[region_keys[active_region]][0] -= 2
            elif key in (68, 100):  # D
                adjusting[region_keys[active_region]][0] += 2
            elif key in (81, 113):  # Q (shrink)
                adjusting[region_keys[active_region]][2] = max(20, adjusting[region_keys[active_region]][2] - 4)
                adjusting[region_keys[active_region]][3] = max(15, adjusting[region_keys[active_region]][3] - 4)
            elif key in (69, 101):  # E (grow)
                adjusting[region_keys[active_region]][2] += 4
                adjusting[region_keys[active_region]][3] += 4
            elif key == 32:  # Space - capture new frame
                while keyboard.is_pressed("space"):
                    pass
                screenshot = np.array(sct.grab(monitor))
                frame = cv2.cvtColor(screenshot, cv2.COLOR_BGRA2BGR)

            display = frame.copy()

            for idx, (name, region) in enumerate(adjusting.items()):
                x, y, rw, rh = region
                color = (0, 255, 255) if idx == active_region else (0, 255, 0)
                thickness = 2 if idx == active_region else 1
                cv2.rectangle(display, (x, y), (x + rw, y + rh), color, thickness)
                label = f"[{idx+1}]{name.upper()}" if idx == active_region else name.upper()
                cv2.putText(display, label, (x, y - 5), cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 1)

            # Show shop slots
            for i, (sx, sy) in enumerate(brd.SHOP_SLOTS):
                cv2.circle(display, (sx, sy), 8, (0, 200, 255), 2)
                cv2.putText(display, str(i), (sx - 4, sy - 12), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 200, 255), 1)

            # Show bench slots
            for i, (bx, by) in enumerate(brd.BENCH_SLOTS):
                cv2.circle(display, (bx, by), 6, (255, 100, 100), 1)

            help_text = "SPACE:capture | 1-6:select | W/A/S/D:move | Q/E:resize | ESC:save+quit"
            cv2.putText(display, help_text, (20, display.shape[0] - 15), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)

            cv2.imshow("TFT Calibration", display)
            cv2.setWindowProperty("TFT Calibration", cv2.WND_PROP_TOPMOST, 1)

        cv2.destroyAllWindows()

        # Save calibration
        if True:  # always save on ESC
            calibration = {
                "gold_region": adjusting["gold"],
                "level_region": adjusting["level"],
                "stage_region": adjusting["stage"],
                "round_timer_region": adjusting["timer"],
                "hp_region": adjusting["hp"],
                "carousel_center_region": adjusting["carousel"],
            }

            # Merge with existing
            existing = {}
            if os.path.exists(OUTPUT_FILE):
                try:
                    with open(OUTPUT_FILE, "r") as f:
                        existing = json.load(f)
                except Exception:
                    pass

            for key in ["shop_slots", "bench_slots", "item_bench_slots", "board_top_left",
                        "board_bottom_right", "hex_width", "hex_height", "board_scan_radius", "resolution"]:
                if key in existing:
                    calibration[key] = existing[key]

            with open(OUTPUT_FILE, "w") as f:
                json.dump(calibration, f, indent=2)
            print(f"\n Da luu calibration vao {OUTPUT_FILE}")


if __name__ == "__main__":
    main()