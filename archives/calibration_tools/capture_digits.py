"""
TFT Bot — Quick Digit Template Capture

Captures digit templates from actual TFT UI.
Run this while in TFT with numbers visible (gold, stage, timer, etc.)
"""

import cv2
import keyboard
import os
import time
import numpy as np
from mss import mss

import board as brd

def capture_and_save_digits():
    """Capture current screen and extract digit regions."""
    print("=" * 60)
    print(" Digit Template Capture")
    print("=" * 60)
    print()
    print("Instructions:")
    print("  1. Have TFT open with numbers visible (gold, stage, etc)")
    print("  2. Nhan SPACE de capture")
    print("  3. Crop tool se mo - click va keo de chon vung chua digit")
    print("  4. Dat ten cho digit do (0-9)")
    print("  5. Lam 10 lan cho cac so 0-9, ca 3 kich thuoc (default, small, large)")
    print("  6. Nhan ESC de thoat")
    print()

    # Ensure directories exist
    for size in ["", "small", "large"]:
        path = f"assets/digits/{size}" if size else "assets/digits"
        os.makedirs(path, exist_ok=True)

    with mss() as sct:
        monitor = sct.monitors[1]

        # Load existing for display
        existing = {}
        for size in ["", "small", "large"]:
            path = f"assets/digits/{size}" if size else "assets/digits"
            if os.path.exists(path):
                for f in os.listdir(path):
                    if f.endswith(".png"):
                        existing[f"{size}/{f}" if size else f] = cv2.imread(f"{path}/{f}")

        print(f"Co {len(existing)} digit templates san")

        while True:
            if keyboard.is_pressed("esc"):
                print("\nThoat.")
                break

            if keyboard.is_pressed("space"):
                while keyboard.is_pressed("space"):
                    pass

                print("\n📸 Capturing...")
                screenshot = np.array(sct.grab(monitor))
                frame = cv2.cvtColor(screenshot, cv2.COLOR_BGRA2BGR)

                # Display the regions
                display = frame.copy()
                regions = [
                    ("GOLD", brd.GOLD_REGION),
                    ("LEVEL", brd.LEVEL_REGION),
                    ("STAGE", brd.STAGE_REGION),
                    ("TIMER", brd.ROUND_TIMER_REGION),
                ]

                for name, (x, y, w, h) in regions:
                    cv2.rectangle(display, (x, y), (x+w, y+h), (0, 255, 0), 2)
                    cv2.putText(display, name, (x, y-8), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2)

                cv2.imshow("Capture", display)
                cv2.setWindowProperty("Capture", cv2.WND_PROP_TOPMOST, 1)
                cv2.waitKey(100)

                print("\n  Regions highlighted in green:")
                for name, (x, y, w, h) in regions:
                    crop = frame[y:y+h, x:x+w]
                    if crop.size > 0:
                        # Try to find digits
                        gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
                        _, binary = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
                        contours, _ = cv2.findContours(binary, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
                        print(f"    {name} ({x},{y},{w},{h}): {len(contours)} contours found")

                print("\n  Chon size: [d]efault [s]mall [l]arge")
                size_choice = input("  Size: ").strip().lower()
                size_map = {"d": "", "s": "small", "l": "large"}
                size_dir = size_map.get(size_choice, "")

                digit_name = input("  Digit name (0-9): ").strip()
                if digit_name not in "0123456789":
                    print("  Bo qua!")
                    continue

                # Let user draw rectangle to crop
                print("\n  Ve rectangle tren anh de chon vung digit...")

                mouse_held = False
                start_x, start_y = 0, 0
                roi = None

                def mouse_callback(event, x, y, flags, param):
                    global mouse_held, start_x, start_y, roi, display
                    if event == cv2.EVENT_LBUTTONDOWN:
                        mouse_held = True
                        start_x, start_y = x, y
                    elif event == cv2.EVENT_MOUSEMOVE and mouse_held:
                        display = frame.copy()
                        cv2.rectangle(display, (start_x, start_y), (x, y), (0, 255, 255), 2)
                        cv2.imshow("Select Digit Region", display)
                    elif event == cv2.EVENT_LBUTTONUP:
                        mouse_held = False
                        x1, x2 = min(start_x, x), max(start_x, x)
                        y1, y2 = min(start_y, y), max(start_y, y)
                        if x2 - x1 > 5 and y2 - y1 > 5:
                            roi = (x1, y1, x2-x1, y2-y1)
                        display = frame.copy()
                        cv2.imshow("Select Digit Region", display)

                cv2.namedWindow("Select Digit Region")
                cv2.setMouseCallback("Select Digit Region", mouse_callback)

                print("  Click and drag to select digit region. Press ENTER when done.")
                while roi is None:
                    key = cv2.waitKey(50) & 0xFF
                    if key == 13:  # Enter
                        break
                    if key == 27:
                        break

                cv2.destroyWindow("Select Digit Region")

                if roi:
                    x, y, w, h = roi
                    # Ensure it's reasonable size
                    h_to_w = h / w if w > 0 else 0
                    if 0.8 < h_to_w < 2.5:  # Reasonable aspect ratio for digits
                        save_path = f"assets/digits/{size_dir}/{digit_name}.png"
                        crop = frame[y:y+h, x:x+w]
                        cv2.imwrite(save_path, crop)
                        print(f"  Da luu: {save_path} ({w}x{h})")
                    else:
                        print(f"  Kich thuoc khong phu hop (w={w}, h={h}, ratio={h_to_w:.2f})")

            time.sleep(0.05)

        cv2.destroyAllWindows()


if __name__ == "__main__":
    capture_and_save_digits()