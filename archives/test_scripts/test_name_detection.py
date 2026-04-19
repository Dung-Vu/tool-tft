"""
TFT Bot V5 - Detect Champions By Name (EasyOCR)

Don gian: Crop ten -> OCR -> Normalize -> Done!
"""
import time
import cv2
import numpy as np
from pathlib import Path
from mss import mss
import vision_core as vision
import board as brd
import config


# Name region config - based on screenshot analysis
# SHOP_SLOTS points to trait area, names are JUST BELOW traits
# Small offset needed to move from traits down to names
NAME_Y_OFFSET = 8    # From slot_y (traits) to top of name area
NAME_HEIGHT = 22     # Height of name area
NAME_WIDTH = 100     # Width of name area (wider to capture full name)

# Try to load calibrated coords if available
try:
    from name_coords import (
        NAME_START_X, NAME_START_Y,
        NAME_WIDTH as CAL_WIDTH,
        NAME_HEIGHT as CAL_HEIGHT,
        SLOT_SPACING
    )
    print(f"Loaded calibrated coords from name_coords.py")
    print(f"  NAME_START: ({NAME_START_X}, {NAME_START_Y})")
    print(f"  NAME_SIZE: {CAL_WIDTH}x{CAL_HEIGHT}")
    print(f"  SLOT_SPACING: {SLOT_SPACING}")
except ImportError:
    NAME_START_X = None
    SLOT_SPACING = None


def preprocess_name_for_ocr(crop: np.ndarray) -> np.ndarray:
    """Preprocess champion name crop for OCR."""
    gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
    # Threshold: name text is white on dark background
    _, binary = cv2.threshold(gray, 180, 255, cv2.THRESH_BINARY)
    return binary


def read_champion_name(crop: np.ndarray, reader) -> str | None:
    """Read champion name from crop using EasyOCR."""
    binary = preprocess_name_for_ocr(crop)
    
    results = reader.readtext(
        binary,
        allowlist='ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz\'',
        min_size=5,
        contrast_ths=0.2,
        width_ths=0.5
    )
    
    if results:
        # Get best result (highest confidence)
        best = max(results, key=lambda x: x[2])
        text = best[1].strip()
        conf = best[2]
        
        if conf > 0.4 and len(text) > 2:
            return text
    
    return None


def detect_shop_champions(screenshot: np.ndarray, reader) -> list[str | None]:
    """Detect all 5 champions in shop by reading their names."""
    results = []
    debug_crops = []

    # Use calibrated coords if available, otherwise use SHOP_SLOTS
    if NAME_START_X is not None and SLOT_SPACING is not None:
        # Calibrated mode: use exact coordinates
        slot_positions = []
        for i in range(5):
            x = NAME_START_X + (i * SLOT_SPACING)
            y = NAME_START_Y
            slot_positions.append((x, y))
    else:
        # Fallback to SHOP_SLOTS + offset
        slot_positions = brd.SHOP_SLOTS

    for i in range(5):
        slot_x, slot_y = slot_positions[i]

        # Crop name region
        if NAME_START_X is not None:
            # Calibrated mode: slot_x,slot_y is already top-left of name
            x1 = slot_x
            y1 = slot_y
            x2 = x1 + CAL_WIDTH
            y2 = y1 + CAL_HEIGHT
        else:
            # Fallback mode: offset from trait area
            x1 = slot_x - NAME_WIDTH // 2
            y1 = slot_y + NAME_Y_OFFSET
            x2 = x1 + NAME_WIDTH
            y2 = y1 + NAME_HEIGHT

        name_crop = screenshot[y1:y2, x1:x2]
        debug_crops.append(name_crop)

        # OCR
        ocr_text = read_champion_name(name_crop, reader)

        if ocr_text:
            # Normalize: "Rek'Sai" -> "RekSai"
            normalized = config.normalize_champion_name(ocr_text)

            # Validate against config
            if normalized in config.CHAMPION_COSTS:
                results.append(normalized)
                print(f"  Slot {i}: '{ocr_text}' -> {normalized} ✓")
            else:
                print(f"  Slot {i}: '{ocr_text}' -> {normalized} (NOT IN CONFIG)")
                results.append(None)
        else:
            print(f"  Slot {i}: <no text>")
            results.append(None)
    
    # Save debug crops
    debug_dir = Path("debug_frames")
    debug_dir.mkdir(exist_ok=True)
    for i, crop in enumerate(debug_crops):
        crop_path = debug_dir / f"ocr_crop_slot_{i}.png"
        cv2.imwrite(str(crop_path), crop)
        
        # Also save preprocessed
        binary = preprocess_name_for_ocr(crop)
        binary_path = debug_dir / f"ocr_binary_slot_{i}.png"
        cv2.imwrite(str(binary_path), binary)
    
    return results


def test_name_detection():
    """Test champion name detection with EasyOCR."""
    print("=" * 60)
    print("TFT Bot V5 - Champion Name Detection (EasyOCR)")
    print("=" * 60)
    print()

    # Initialize EasyOCR
    print("[1/4] Load EasyOCR...")
    try:
        import easyocr
        reader = easyocr.Reader(['en'], gpu=False, verbose=False)
        print("  -> EasyOCR loaded")
    except ImportError:
        print("  -> EasyOCR not installed!")
        print("  Install: pip install easyocr")
        return

    # Capture
    print("\n[2/4] Chup man hinh...")
    with mss() as sct:
        screenshot = np.array(sct.grab(sct.monitors[1]))
    print(f"  -> {screenshot.shape}")

    # Detect
    print("\n[3/4] Detect champions (OCR)...")
    champions = detect_shop_champions(screenshot, reader)

    # Save debug
    print("\n[4/4] Luu debug...")
    debug_dir = Path("debug_frames")
    debug_dir.mkdir(exist_ok=True)
    
    # Save annotated screenshot
    annotated = screenshot.copy()
    for i, champ in enumerate(champions):
        if NAME_START_X is not None and SLOT_SPACING is not None:
            # Calibrated mode
            slot_x = NAME_START_X + (i * SLOT_SPACING)
            slot_y = NAME_START_Y
            w, h = CAL_WIDTH, CAL_HEIGHT
        else:
            # Fallback mode
            slot_x, slot_y = brd.SHOP_SLOTS[i]
            w, h = NAME_WIDTH, NAME_HEIGHT
            slot_x = slot_x - w // 2
            slot_y = slot_y + NAME_Y_OFFSET

        label = champ or "Unknown"
        color = (0, 255, 0) if champ else (0, 0, 255)

        # Draw box around name region
        cv2.rectangle(annotated, (slot_x, slot_y), (slot_x + w, slot_y + h), color, 2)

        # Draw label above
        cv2.putText(annotated, label, (slot_x, slot_y - 5),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.45, color, 2)
    
    output_path = debug_dir / f"ocr_detect_{time.strftime('%Y%m%d_%H%M%S')}.png"
    cv2.imwrite(str(output_path), annotated[:, :, :3])
    print(f"  -> {output_path}")

    # Summary
    print("\n" + "=" * 60)
    print("KET QUA:")
    print("=" * 60)
    print(f"Champions: {champions}")
    detected = [c for c in champions if c]
    print(f"Detected: {len(detected)}/5")
    
    if len(detected) >= 4:
        print("[EXCELLENT]")
    elif len(detected) >= 3:
        print("[SUCCESS]")
    elif len(detected) >= 1:
        print("[PARTIAL]")
    else:
        print("[FAIL]")
        print("\nTroubleshooting:")
        print("  1. Dam bao TFT dang chay o 1920x1080")
        print("  2. Check debug crops: debug_frames/ocr_crop_slot_X.png")
        print("  3. Check binary: debug_frames/ocr_binary_slot_X.png")
        print("  4. Adjust NAME_Y_OFFSET, NAME_WIDTH, NAME_HEIGHT")


if __name__ == "__main__":
    print("Dam bao TFT dang chay o 1920x1080 Borderless Windowed")
    print("Co EasyOCR da cai dat")
    print()
    
    for i in range(3, 0, -1):
        print(f"  {i}...")
        time.sleep(1)
    print()

    test_name_detection()
    print("\nDone!")
