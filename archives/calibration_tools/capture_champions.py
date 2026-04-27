"""
TFT Bot — Champion Screenshot Capture Tool

Run this script while in TFT Practice Tool.
1. Open the shop so champions are visible
2. Press SPACE to capture the current shop
3. The script crops each of the 5 shop slots
4. You type the champion name for each slot (or ENTER to skip)
5. Saved to assets/champions/{name}.png

Press ESC to quit.
"""

import cv2
import keyboard
import os
import numpy as np
from mss import mss

import board as brd

OUTPUT_DIR = "assets/champions"
CROP_HALF_W = 60
CROP_HALF_H = 40


def main():
    print("=" * 60)
    print("🎮 TFT Champion Capture Tool")
    print("=" * 60)
    print()
    print("Hướng dẫn:")
    print("  1. Vào TFT Practice Tool (hoặc game bình thường)")
    print("  2. Để shop mở và hiện tướng")
    print("  3. Nhấn SPACE để chụp shop")
    print("  4. Gõ tên tướng cho từng slot (Enter để bỏ qua)")
    print("  5. Nhấn ESC để thoát")
    print()

    os.makedirs(OUTPUT_DIR, exist_ok=True)
    existing = os.listdir(OUTPUT_DIR)
    print(f"📁 Đã có {len(existing)} ảnh tướng trong {OUTPUT_DIR}/")
    if existing:
        names = [os.path.splitext(f)[0] for f in existing if f.endswith(".png")]
        print(f"   {names}")
    print()
    print("🔥 Sẵn sàng! Nhấn SPACE khi shop đang mở...")

    with mss() as sct:
        monitor = sct.monitors[1]

        while True:
            if keyboard.is_pressed("esc"):
                print("\n🛑 Thoát.")
                break

            if keyboard.is_pressed("space"):
                # Debounce
                while keyboard.is_pressed("space"):
                    pass

                # Capture screen
                screenshot = np.array(sct.grab(monitor))
                screenshot_bgr = cv2.cvtColor(screenshot, cv2.COLOR_BGRA2BGR)

                print("\n📸 Đã chụp shop! Đang cắt 5 slots...")

                for i, (slot_x, slot_y) in enumerate(brd.SHOP_SLOTS):
                    x1 = max(0, slot_x - CROP_HALF_W)
                    y1 = max(0, slot_y - CROP_HALF_H)
                    x2 = min(screenshot_bgr.shape[1], slot_x + CROP_HALF_W)
                    y2 = min(screenshot_bgr.shape[0], slot_y + CROP_HALF_H)
                    crop = screenshot_bgr[y1:y2, x1:x2]

                    # Show the crop in a window
                    window_name = f"Slot {i}"
                    cv2.imshow(window_name, cv2.resize(crop, (240, 160)))
                    cv2.waitKey(500)

                    name = input(f"  Slot {i} — Tên tướng (Enter để bỏ qua): ").strip()

                    cv2.destroyWindow(window_name)

                    if name:
                        filepath = os.path.join(OUTPUT_DIR, f"{name}.png")
                        cv2.imwrite(filepath, crop)
                        print(f"    ✅ Lưu: {filepath}")
                    else:
                        print(f"    ⏭️ Bỏ qua slot {i}")

                cv2.destroyAllWindows()
                print("\n🔥 Tiếp tục! Reroll shop rồi nhấn SPACE lại...")

            # Small sleep to avoid CPU burn
            import time
            time.sleep(0.05)


if __name__ == "__main__":
    main()
