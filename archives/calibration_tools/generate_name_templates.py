"""
Generate name templates - FINAL FINAL

From context image, name "K'Sai" is VISIBLE below green line.
Current crop starts too high (captures green line).
Need to start crop LOWER to capture only the name.
"""
import cv2
import numpy as np
from pathlib import Path

SCREENSHOT_PATH = "debug_frames/shop_test_20260419_135126.png"
KNOWN_CHAMPS = {0: "RekSai", 1: "Caitlyn", 2: "Veigar"}
SHOP_SLOTS = [(574, 999), (775, 988), (984, 992), (1176, 991), (1386, 994)]

# Adjusted: Start LOWER to avoid green line
NAME_TOP_OFFSET = 38   # From slot_y to top of name (was 32, increased to skip green line)
NAME_HEIGHT = 18       # Height of name area (smaller)
NAME_WIDTH = 70        # Width of name area

def main():
    print("Generating name templates (FINAL FINAL)...")
    
    screenshot = cv2.imread(SCREENSHOT_PATH)
    if screenshot is None:
        print(f"Error: Cannot load {SCREENSHOT_PATH}")
        return
    
    print(f"Screenshot: {screenshot.shape}")
    
    output_dir = Path("assets/champion_names")
    output_dir.mkdir(exist_ok=True, parents=True)
    
    for slot_idx, champ_name in KNOWN_CHAMPS.items():
        slot_x, slot_y = SHOP_SLOTS[slot_idx]
        
        # Name region (below green line, skip the line)
        x1 = slot_x - NAME_WIDTH // 2
        y1 = slot_y + NAME_TOP_OFFSET
        x2 = x1 + NAME_WIDTH
        y2 = y1 + NAME_HEIGHT
        
        name_crop = screenshot[y1:y2, x1:x2]
        
        # Save template
        output_path = output_dir / f"{champ_name}.png"
        cv2.imwrite(str(output_path), name_crop)
        print(f"  Template: {output_path} ({name_crop.shape})")
        
        # Also save full slot context
        full_context = screenshot[
            slot_y - 10:slot_y + 70,
            slot_x - 50:slot_x + 50
        ]
        debug_path = Path("debug_frames") / f"slot_context_{champ_name}.png"
        cv2.imwrite(str(debug_path), full_context)
    
    print(f"\nGenerated {len(KNOWN_CHAMPS)} templates")
    print("Check debug_frames/slot_context_*.png for full context")

if __name__ == "__main__":
    main()
