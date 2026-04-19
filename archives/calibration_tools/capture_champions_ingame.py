"""
Capture Champions From Game

Chup champions tu game va luu lam templates.
"""

import cv2
import time
from pathlib import Path
from vision_v2 import ScreenshotCapture, detect_ui_regions

def capture_champions_from_game():
    """Capture all champions from shop."""
    print("=" * 60)
    print("Capture Champions From Game")
    print("=" * 60)
    print()
    print("Instructions:")
    print("  1. Mo TFT, vao shop (khong mua gi het)")
    print("  2. Chac chan co 5 champions khac nhau trong shop")
    print("  3. Nhan Enter de chup va capture")
    print()
    
    input("Nhan Enter khi san sang...")
    
    # Capture screenshot
    capture = ScreenshotCapture()
    screenshot = capture.capture()
    
    # Detect UI regions
    regions = detect_ui_regions(screenshot)
    
    print(f"Detected {len(regions.shop_slots)} shop slots")
    
    # Create output directory
    output_dir = Path("assets/champions")
    output_dir.mkdir(exist_ok=True)
    
    # Crop and save each champion
    for i, slot_bbox in enumerate(regions.shop_slots):
        x1, y1, x2, y2 = slot_bbox
        
        # Extract champion portrait (adjust crop to get only champion, not background)
        # Portrait is typically in the center-top of slot
        portrait_x1 = x1 + 10
        portrait_y1 = y1 + 10
        portrait_x2 = x2 - 10
        portrait_y2 = y1 + 100  # Only top portion where champion is
        
        champion_roi = screenshot[portrait_y1:portrait_y2, portrait_x1:portrait_x2]
        
        # Save
        filename = f"champion_slot_{i}.png"
        filepath = output_dir / filename
        cv2.imwrite(str(filepath), champion_roi)
        
        print(f"  Saved: {filename} ({champion_roi.shape})")
    
    print()
    print("Done! Champions saved to assets/champions/")
    print()
    print("Next steps:")
    print("  1. Rename files to champion names (e.g., champion_slot_0.png -> KaiSa.png)")
    print("  2. Run test again: python test_vision_ingame.py")


if __name__ == "__main__":
    capture_champions_from_game()
