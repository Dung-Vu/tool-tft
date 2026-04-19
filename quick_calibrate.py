"""
TFT Bot — Quick Calibration Update

Analyzes a screenshot and updates calibration.json with corrected regions
for gold, level, stage, and timer.

Usage:
    python quick_calibrate.py
    - Make sure TFT is open and visible on screen
    - The script will capture and analyze regions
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


def _load_existing():
    if os.path.exists(OUTPUT_FILE):
        try:
            with open(OUTPUT_FILE, "r") as f:
                return json.load(f)
        except Exception:
            pass
    return {}


def analyze_region(frame, region, label=""):
    """Analyze a region and see if it has digits."""
    x, y, w, h = region
    crop = frame[y:y+h, x:x+w]
    if crop.size == 0:
        return {"empty": True}

    gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
    _, binary = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    contours, _ = cv2.findContours(binary, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

    # Filter small contours
    significant = [c for c in contours if cv2.contourArea(c) > 20]

    return {
        "contours": len(contours),
        "significant": len(significant),
        "mean_brightness": float(np.mean(gray)),
        "variance": float(np.var(gray)),
    }


def main():
    print("=" * 60)
    print(" TFT Quick Calibration")
    print("=" * 60)
    print()
    print("Make sure TFT is visible on screen, then press SPACE...")
    print()

    existing = _load_existing()

    with mss() as sct:
        monitor = sct.monitors[1]

        while not keyboard.is_pressed("space"):
            time.sleep(0.05)

        while keyboard.is_pressed("space"):
            pass

        print("Capturing...")
        screenshot = np.array(sct.grab(monitor))
        frame = cv2.cvtColor(screenshot, cv2.COLOR_BGRA2BGR)

        # Analyze current regions
        print("\nCurrent calibration analysis:")
        for name, region in [
            ("gold", brd.GOLD_REGION),
            ("level", brd.LEVEL_REGION),
            ("stage", brd.STAGE_REGION),
            ("timer", brd.ROUND_TIMER_REGION),
            ("hp", brd.HP_REGION),
        ]:
            info = analyze_region(frame, region, name)
            print(f"  {name:8} {str(region):30} bright={info.get('mean_brightness', 0):.1f} var={info.get('variance', 0):.0f} contours={info.get('contours', 0)}")

        # Show regions on screen
        display = frame.copy()
        for name, (x, y, w, h) in [
            ("GOLD", brd.GOLD_REGION),
            ("LEVEL", brd.LEVEL_REGION),
            ("STAGE", brd.STAGE_REGION),
            ("TIMER", brd.ROUND_TIMER_REGION),
            ("HP", brd.HP_REGION),
        ]:
            cv2.rectangle(display, (x, y), (x+w, y+h), (0, 255, 0), 2)
            cv2.putText(display, name, (x, y-5), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 1)

        # Save preview
        os.makedirs("debug_frames", exist_ok=True)
        cv2.imwrite("debug_frames/calibration_preview.png", display)
        print("\nPreview saved to debug_frames/calibration_preview.png")

        # Let user adjust via arrow keys
        print("\nAdjust regions with keys:")
        print("  W/A/S/D - move selected region")
        print("  1-5 - select region")
        print("  SPACE - recapture")
        print("  ESC - save and quit")

        adjusting = {
            "gold": list(brd.GOLD_REGION),
            "level": list(brd.LEVEL_REGION),
            "stage": list(brd.STAGE_REGION),
            "timer": list(brd.ROUND_TIMER_REGION),
            "hp": list(brd.HP_REGION),
        }

        region_keys = ["gold", "level", "stage", "timer", "hp"]
        active = 0

        while True:
            d = frame.copy()

            # Draw regions
            for i, (name, region) in enumerate(adjusting.items()):
                x, y, w, h = region
                color = (0, 255, 255) if i == active else (0, 255, 0)
                thick = 3 if i == active else 2
                cv2.rectangle(d, (x, y), (x+w, y+h), color, thick)
                label = f"[{i+1}] {name.upper()}" if i == active else name.upper()
                cv2.putText(d, label, (x, y-6), cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 1)

            # Show shop/bench slots too
            for i, (sx, sy) in enumerate(brd.SHOP_SLOTS):
                cv2.circle(d, (sx, sy), 10, (255, 0, 255), 2)
            for i, (bx, by) in enumerate(brd.BENCH_SLOTS):
                cv2.circle(d, (bx, by), 6, (255, 255, 0), 1)

            help_text = "SPACE:recapture | 1-5:select | WASD:move | Q/E:resize | ESC:save"
            cv2.putText(d, help_text, (20, d.shape[0]-15), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255,255,255), 1)

            cv2.imshow("Quick Calibrate", d)
            cv2.setWindowProperty("Quick Calibrate", cv2.WND_PROP_TOPMOST, 1)
            cv2.waitKey(50)

            if keyboard.is_pressed("esc"):
                break

            if keyboard.is_pressed("space"):
                while keyboard.is_pressed("space"):
                    pass
                screenshot = np.array(sct.grab(monitor))
                frame = cv2.cvtColor(screenshot, cv2.COLOR_BGRA2BGR)

            key = cv2.waitKey(10) & 0xFF
            if key == 49: active = 0
            elif key == 50: active = 1
            elif key == 51: active = 2
            elif key == 52: active = 3
            elif key == 53: active = 4
            elif key in (87, 119): adjusting[region_keys[active]][1] -= 2
            elif key in (83, 115): adjusting[region_keys[active]][1] += 2
            elif key in (65, 97): adjusting[region_keys[active]][0] -= 2
            elif key in (68, 100): adjusting[region_keys[active]][0] += 2
            elif key in (81, 113):
                adjusting[region_keys[active]][2] = max(20, adjusting[region_keys[active]][2] - 5)
                adjusting[region_keys[active]][3] = max(15, adjusting[region_keys[active]][3] - 5)
            elif key in (69, 101):
                adjusting[region_keys[active]][2] += 5
                adjusting[region_keys[active]][3] += 5

        cv2.destroyAllWindows()

        # Build new calibration
        new_cal = {
            "gold_region": adjusting["gold"],
            "level_region": adjusting["level"],
            "stage_region": adjusting["stage"],
            "round_timer_region": adjusting["timer"],
            "hp_region": adjusting["hp"],
        }

        # Preserve existing board/position data
        for key in ["shop_slots", "bench_slots", "item_bench_slots", "board_top_left",
                    "board_bottom_right", "hex_width", "hex_height", "board_scan_radius", "resolution"]:
            if key in existing:
                new_cal[key] = existing[key]

        with open(OUTPUT_FILE, "w") as f:
            json.dump(new_cal, f, indent=2)

        print(f"\nCalibration saved to {OUTPUT_FILE}")
        print("New regions:")
        for k, v in new_cal.items():
            if "region" in k:
                print(f"  {k}: {v}")


if __name__ == "__main__":
    main()