"""
Capture Champion Names From Game

Chup ten cua champions tu shop va luu lam templates.
"""
import cv2
import numpy as np
import time
from pathlib import Path
from mss import mss
import vision_core as vision
import board as brd
import config


def capture_names_from_game():
    """Capture champion names from shop."""
    print("=" * 60)
    print("Capture Champion Names From Game")
    print("=" * 60)
    print()
    print("Instructions:")
    print("  1. Mo TFT, vao shop (khong mua gi het)")
    print("  2. Chac chan co 5 champions khac nhau trong shop")
    print("  3. Nhan Enter de chup va capture")
    print("  4. Nhap ten champion hien thi trong slot (dung format: RekSai, Caitlyn, etc.)")
    print()

    # Create output directory
    output_dir = Path("assets/champion_names")
    output_dir.mkdir(exist_ok=True)

    # Name region config (relative to shop slot center)
    NAME_Y_OFFSET = 12  # Below slot center
    NAME_HALF_W = 40
    NAME_HALF_H = 12

    capture_count = 0

    while capture_count < 60:  # Capture all 60 champions
        print(f"\nCaptured {capture_count}/60 champions. Press Ctrl+C to finish.")
        input("Press Enter to capture...")

        # Capture screenshot
        with mss() as sct:
            screenshot = np.array(sct.grab(sct.monitors[1]))

        # Capture all 5 slots
        for i in range(5):
            slot_x, slot_y = brd.SHOP_SLOTS[i]
            name_x = slot_x
            name_y = slot_y + NAME_Y_OFFSET

            # Crop name region
            name_crop = vision._crop_region(
                screenshot,
                name_x,
                name_y,
                half_w=NAME_HALF_W,
                half_h=NAME_HALF_H,
                frame_origin=(0, 0)
            )

            # Save raw crop
            temp_path = output_dir / f"_temp_slot_{i}.png"
            cv2.imwrite(str(temp_path), name_crop)

            # Display crop (resize for visibility)
            display_crop = cv2.resize(name_crop, (0, 0), fx=3, fy=3)
            cv2.imshow(f"Slot {i} - Name", display_crop)

        cv2.waitKey(0)
        cv2.destroyAllWindows()

        # Ask user to name each slot
        for i in range(5):
            champ_name = input(f"Slot {i} champion name (or 'skip'): ").strip()
            
            if champ_name.lower() == 'skip':
                continue
            
            # Normalize name
            normalized = config.normalize_champion_name(champ_name)
            
            # Load temp crop
            temp_path = output_dir / f"_temp_slot_{i}.png"
            name_crop = cv2.imread(str(temp_path))
            
            if name_crop is not None:
                # Save with normalized name
                output_path = output_dir / f"{normalized}.png"
                cv2.imwrite(str(output_path), name_crop)
                print(f"  Saved: {output_path}")
                capture_count += 1

    print(f"\nDone! Captured {capture_count} champion names.")
    print(f"Templates saved to: {output_dir}")


if __name__ == "__main__":
    print("Make sure TFT is running at 1920x1080 Borderless Windowed")
    print("Starting in 3 seconds...")

    for i in range(3, 0, -1):
        print(f"  {i}...")
        time.sleep(1)
    print()

    capture_names_from_game()

    print("Done!")
