"""
TFT Bot V5 - Test Vision Trong Game

Chup man hinh va detect champions trong shop.
Focus: Find correct Y offset for champion portraits.
"""

import time
import cv2
import numpy as np
from pathlib import Path
from mss import mss

import vision_core as vision
import board as brd


def test_shop_detection():
    """Test detect champions trong shop."""
    print("=" * 60)
    print("TFT Bot V5 - Shop Detection Test")
    print("=" * 60)
    print()

    # 1. Capture screenshot
    print("[1/4] Chup man hinh...")
    with mss() as sct:
        monitor = sct.monitors[1]
        screenshot = np.array(sct.grab(monitor))
    
    print(f"  -> Screenshot: {screenshot.shape}")
    
    debug_dir = Path("debug_frames")
    debug_dir.mkdir(exist_ok=True)

    # 2. Test multiple Y offsets
    print("\n[2/4] Testing Y offsets for portrait location...")
    
    templates = vision.load_champion_templates("assets/champions")
    print(f"  -> Loaded {len(templates)} templates")
    
    # Test a wide range of Y offsets
    # SHOP_SLOTS points to text area, portrait should be ABOVE (lower Y value)
    # But previous tests show we need to go DOWN (higher Y) from current position
    
    # Based on analysis:
    # - Current SHOP_SLOTS Y: ~990-1000 (points to text area)
    # - Portrait center should be: ~950-980 (above text, below traits)
    
    test_offsets = range(-60, 21, 10)  # Test from -60 to +20
    
    results = []
    
    for slot_idx in range(5):
        slot_x, slot_y = brd.SHOP_SLOTS[slot_idx]
        print(f"\n  Slot {slot_idx}: base=({slot_x},{slot_y})")
        
        slot_results = []
        
        for offset in test_offsets:
            crop_y = slot_y + offset
            
            crop = vision._crop_region(
                screenshot, 
                slot_x, 
                crop_y, 
                half_w=45, 
                half_h=40,
                frame_origin=(0, 0)
            )
            
            name, conf = vision._match_name_in_crop(
                crop,
                templates,
                scales=(1.0, 0.85, 0.7),
                threshold=0.35,
            )
            
            slot_results.append((offset, name, conf))
            
            marker = ">>> " if conf > 0.50 else "    "
            print(f"{marker}offset {offset:+4d}: {name or 'N/A':15s} (conf: {conf:.2f})")
        
        # Find best offset for this slot
        best = max(slot_results, key=lambda x: x[2])
        results.append((slot_idx, best))
        print(f"      Best offset: {best[0]:+d} -> {best[1] or 'N/A'} (conf: {best[2]:.2f})")

    # 3. Save debug crops for best matches
    print("\n[3/4] Saving debug crops for best matches...")
    
    for slot_idx, (offset, name, conf) in results:
        if conf > 0.45:
            slot_x, slot_y = brd.SHOP_SLOTS[slot_idx]
            crop_y = slot_y + offset
            
            crop = vision._crop_region(
                screenshot,
                slot_x,
                crop_y,
                half_w=45,
                half_h=40,
                frame_origin=(0, 0)
            )
            
            crop_path = debug_dir / f"slot_{slot_idx}_best_crop_offset{offset:+d}.png"
            cv2.imwrite(str(crop_path), crop)
            print(f"  -> Saved: {crop_path} ({name}, conf={conf:.2f})")

    # 4. Summary
    print("\n" + "=" * 60)
    print("SUMMARY:")
    print("=" * 60)
    
    good_matches = [(idx, off, name, conf) for idx, (off, name, conf) in results if conf > 0.45]
    
    if good_matches:
        print(f"Found {len(good_matches)} good matches:")
        for idx, off, name, conf in good_matches:
            print(f"  Slot {idx}: offset={off:+d} -> {name} (conf: {conf:.2f})")
        
        # Calculate average best offset
        avg_offset = sum(off for _, off, _, _ in good_matches) / len(good_matches)
        print(f"\nRecommended PORTRAIT_Y_OFFSET: {int(avg_offset):+d}")
    else:
        print("No good matches found!")
        print("Possible issues:")
        print("  1. Champion templates don't match in-game portraits")
        print("  2. Need to recalibrate shop slot positions")
        print("  3. Threshold too high, try lowering")
    
    print()


if __name__ == "__main__":
    print("Dam bao TFT dang chay o 1920x1080 Borderless Windowed")
    print("Dang chup man hinh trong 3 giay...")

    for i in range(3, 0, -1):
        print(f"  {i}...")
        time.sleep(1)
    print()

    test_shop_detection()

    print("Done!")
