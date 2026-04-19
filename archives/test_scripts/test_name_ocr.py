"""
Test OCR de doc ten champions tu shop
"""
import time
import cv2
import numpy as np
from pathlib import Path
from mss import mss
import vision_core as vision
import board as brd


def preprocess_name_for_ocr(crop: np.ndarray) -> np.ndarray:
    """Preprocess champion name crop for OCR."""
    # Convert to grayscale
    gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
    
    # Threshold to get white text on black background
    _, binary = cv2.threshold(gray, 180, 255, cv2.THRESH_BINARY)
    
    return binary


def test_name_detection():
    """Test detect champion names from shop."""
    print("=" * 60)
    print("TFT Bot V5 - Champion Name Detection Test (OCR)")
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

    # 2. Crop name regions
    print("\n[2/4] Crop name regions...")
    
    # Name is at bottom of shop slot, about 15-20 pixels below slot center
    # Based on calibration: shop_slots point to bottom area of card
    # Name region: ~80px wide, ~20px tall, centered on slot_x
    
    NAME_Y_OFFSET = 12  # Below slot center
    NAME_HALF_W = 40
    NAME_HALF_H = 12
    
    name_crops = []
    
    for i in range(5):
        slot_x, slot_y = brd.SHOP_SLOTS[i]
        name_x = slot_x
        name_y = slot_y + NAME_Y_OFFSET
        
        name_crop = vision._crop_region(
            screenshot,
            name_x,
            name_y,
            half_w=NAME_HALF_W,
            half_h=NAME_HALF_H,
            frame_origin=(0, 0)
        )
        
        name_crops.append((name_x, name_y, name_crop))
        
        # Save raw crop
        crop_path = debug_dir / f"name_{i}_raw.png"
        cv2.imwrite(str(crop_path), name_crop)
        
        # Save preprocessed crop
        binary = preprocess_name_for_ocr(name_crop)
        binary_path = debug_dir / f"name_{i}_binary.png"
        cv2.imwrite(str(binary_path), binary)
        
        print(f"  Slot {i}: ({name_x},{name_y}) -> {name_crop.shape}")

    # 3. Try OCR with EasyOCR or Tesseract
    print("\n[3/4] Try OCR...")
    
    try:
        import easyocr
        print("  Using EasyOCR...")
        reader = easyocr.Reader(['en'], gpu=False, verbose=False)
        
        for i, (nx, ny, crop) in enumerate(name_crops):
            binary = preprocess_name_for_ocr(crop)
            results = reader.readtext(binary, allowlist='ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz\'')
            
            if results:
                text = ' '.join([r[1] for r in results])
                conf = sum([r[2] for r in results]) / len(results)
                print(f"  Slot {i}: '{text}' (conf: {conf:.2f})")
            else:
                print(f"  Slot {i}: <no text detected>")
                
    except ImportError:
        print("  EasyOCR not installed. Install with: pip install easyocr")
        print("  Alternatively, install tesseract-py:")
        print("  pip install pytesseract")
        print("  And tesseract-ocr from: https://github.com/UB-Mannheim/tesseract/wiki")
        
        # Fallback: try template matching on name region
        print("\n  Fallback: Using text template matching...")
        
        # Load champion name templates
        name_templates = {}
        name_template_dir = Path("assets/champion_names")
        if name_template_dir.exists():
            for f in name_template_dir.glob("*.png"):
                name = f.stem
                template = cv2.imread(str(f), cv2.IMREAD_GRAYSCALE)
                if template is not None:
                    name_templates[name] = template
            print(f"  Loaded {len(name_templates)} name templates")
        else:
            print("  No name templates found. Need to create assets/champion_names/")

    # 4. Summary
    print("\n" + "=" * 60)
    print("SUMMARY:")
    print("=" * 60)
    print(f"Name crops saved to: {debug_dir}")
    print("  - name_X_raw.png: Original crop")
    print("  - name_X_binary.png: Preprocessed for OCR")
    print()
    print("Next steps:")
    print("  1. Check binary images to verify text is clear")
    print("  2. Install easyocr: pip install easyocr")
    print("  3. Or create text templates for template matching")
    print()


if __name__ == "__main__":
    print("Dam bao TFT dang chay o 1920x1080 Borderless Windowed")
    print("Dang chup man hinh trong 3 giay...")

    for i in range(3, 0, -1):
        print(f"  {i}...")
        time.sleep(1)
    print()

    test_name_detection()

    print("Done!")
