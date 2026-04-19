"""
TFT Bot - Test Shop Detection + Buy

Test standalone: Chụp màn hình → detect shop → show kết quả → (optional) buy

Usage:
    python test_shop_buy.py --comp comps/nova_graves.json
    python test_shop_buy.py --comp comps/nova_graves.json --buy  # Actually click
"""
from __future__ import annotations

import argparse
import time
import os
import cv2
import numpy as np
from mss import mss
from pathlib import Path

import board as brd
import config
import vision_core

# Try import OCR
try:
    import easyocr
    HAS_OCR = True
except ImportError:
    HAS_OCR = False


def capture_shop_regions(screenshot: np.ndarray, save_debug=True):
    """Capture and display all 5 shop slot regions."""
    print("\n" + "=" * 60)
    print("SHOP SLOT REGIONS")
    print("=" * 60)
    
    debug_dir = Path("debug_frames")
    debug_dir.mkdir(exist_ok=True)
    
    for i in range(5):
        slot_x, slot_y = brd.SHOP_SLOTS[i]
        
        # Crop region (same as vision_core uses)
        x1 = max(0, slot_x - 70)
        y1 = max(0, slot_y - 50)
        x2 = min(screenshot.shape[1], slot_x + 70)
        y2 = min(screenshot.shape[0], slot_y + 50)
        
        crop = screenshot[y1:y2, x1:x2]
        
        # Also try OCR region if calibrated
        try:
            from name_coords import NAME_START_X, NAME_START_Y, NAME_WIDTH, NAME_HEIGHT, SLOT_SPACING
            ocr_x = NAME_START_X + (i * SLOT_SPACING)
            ocr_y = NAME_START_Y
            ocr_crop = screenshot[ocr_y:ocr_y+NAME_HEIGHT, ocr_x:ocr_x+NAME_WIDTH]
            
            if save_debug:
                cv2.imwrite(str(debug_dir / f"shop_slot_{i}_full.png"), crop)
                cv2.imwrite(str(debug_dir / f"shop_slot_{i}_name.png"), ocr_crop)
            
            print(f"\n  Slot {i}:")
            print(f"    Full crop: ({x1},{y1}) to ({x2},{y2}) -> {crop.shape}")
            print(f"    Name crop: ({ocr_x},{ocr_y}) to ({ocr_x+NAME_WIDTH},{ocr_y+NAME_HEIGHT}) -> {ocr_crop.shape}")
        except ImportError:
            if save_debug:
                cv2.imwrite(str(debug_dir / f"shop_slot_{i}.png"), crop)
            print(f"\n  Slot {i}: ({x1},{y1}) to ({x2},{y2}) -> {crop.shape}")
    
    if save_debug:
        print(f"\n  [OK] Debug images saved to {debug_dir}/")


def detect_shop_with_ocr(screenshot: np.ndarray, reader):
    """Detect shop champions using OCR only."""
    print("\n" + "=" * 60)
    print("OCR DETECTION")
    print("=" * 60)
    
    try:
        from name_coords import NAME_START_X, NAME_START_Y, NAME_WIDTH, NAME_HEIGHT, SLOT_SPACING
        
        results = []
        for i in range(5):
            x = NAME_START_X + (i * SLOT_SPACING)
            y = NAME_START_Y
            
            crop = screenshot[y:y+NAME_HEIGHT, x:x+NAME_WIDTH]
            if crop.size == 0:
                results.append(None)
                print(f"  Slot {i}: crop empty")
                continue
            
            # Preprocess
            gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
            _, binary = cv2.threshold(gray, 180, 255, cv2.THRESH_BINARY)
            
            # OCR
            ocr_results = reader.readtext(
                binary,
                allowlist='ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz\'',
                min_size=5,
                contrast_ths=0.2,
                width_ths=0.5
            )
            
            if ocr_results:
                best = max(ocr_results, key=lambda x: x[2])
                text = best[1].strip()
                conf = best[2]
                
                normalized = config.normalize_champion_name(text)
                in_config = normalized in config.CHAMPION_COSTS
                
                results.append(normalized if in_config else None)
                print(f"  Slot {i}: '{text}' -> {normalized} (conf={conf:.2f}, in_config={in_config})")
            else:
                results.append(None)
                print(f"  Slot {i}: <no text>")
        
        return results
    except ImportError:
        print("  [WARN] No calibrated coords (name_coords.py)")
        return [None] * 5


def detect_shop_with_templates(screenshot: np.ndarray, templates: dict):
    """Detect shop champions using template matching."""
    print("\n" + "=" * 60)
    print("TEMPLATE MATCHING DETECTION")
    print("=" * 60)
    
    results = []
    for i in range(5):
        slot_x, slot_y = brd.SHOP_SLOTS[i]
        
        # Crop champion portrait area (above the name)
        portrait_x = slot_x
        portrait_y = slot_y - 60  # Portrait is above name
        crop = screenshot[portrait_y-30:portrait_y+30, slot_x-35:slot_x+35]
        
        if crop.size == 0:
            results.append(None)
            print(f"  Slot {i}: crop empty")
            continue
        
        # Convert to grayscale
        crop_gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
        
        best_name = None
        best_score = 0.0
        
        for name, template in templates.items():
            if template is None:
                continue
            
            # Template should be grayscale
            tpl_gray = cv2.cvtColor(template, cv2.COLOR_BGR2GRAY) if len(template.shape) == 3 else template
            
            # Resize template to match crop size
            tpl_resized = cv2.resize(tpl_gray, (crop_gray.shape[1], crop_gray.shape[0]))
            
            res = cv2.matchTemplate(crop_gray, tpl_resized, cv2.TM_CCOEFF_NORMED)
            _, score, _, _ = cv2.minMaxLoc(res)
            
            if score > best_score:
                best_score = score
                best_name = name
        
        if best_score > 0.4:
            results.append(best_name)
            print(f"  Slot {i}: {best_name} (score={best_score:.3f})")
        else:
            results.append(None)
            print(f"  Slot {i}: <no match> (best={best_name}, score={best_score:.3f})")
    
    return results


def test_buy(results: list, comp: dict, dry_run=True):
    """Test buying detected champions."""
    print("\n" + "=" * 60)
    print("BUY DECISIONS")
    print("=" * 60)

    # Handle None or empty results
    if not results:
        print("\n  [WARN] No detection results to process")
        return

    buy_priority = config.get_buy_priority(comp)
    print(f"\n  Comp: {comp['name']}")
    print(f"  Buy priority: {buy_priority}")
    
    # Show shop slot coordinates for debugging
    print("\n  Shop slot coordinates:")
    for i in range(5):
        coords = brd.get_shop_slot_center(i)
        print(f"    Slot {i}: {coords}")
    
    print()

    bought_count = 0

    for slot_idx, champ_name in enumerate(results):
        if not champ_name:
            print(f"  Slot {slot_idx}: SKIP (no detection)")
            continue

        should_buy = config.should_buy(champ_name, comp)
        cost = config.get_champion_cost(champ_name)

        status = "BUY" if should_buy else "SKIP"
        print(f"  Slot {slot_idx}: {champ_name} ({cost}g) -> {status}")

        if should_buy:
            slot_coords = brd.get_shop_slot_center(slot_idx)
            if dry_run:
                print(f"    [DRY-RUN] Would click ({slot_coords[0]}, {slot_coords[1]})")
            else:
                print(f"    -> CLICKING ({slot_coords[0]}, {slot_coords[1]})")
                import input_handler as inp
                import time
                
                # Use input_handler's click function (uses SendInput)
                # This does a quick move + click with proper timing
                inp.click(slot_coords[0], slot_coords[1])
                
                time.sleep(0.25)  # Wait for game to register
                
                bought_count += 1

    if dry_run:
        print(f"\n  [DRY-RUN] No clicks made")
    else:
        print(f"\n  [REAL] Bought {bought_count} champion(s)")


def main():
    parser = argparse.ArgumentParser(description="Test Shop Detection + Buy")
    parser.add_argument("--comp", default="comps/nova_graves.json", help="Comp JSON")
    parser.add_argument("--buy", action="store_true", help="Actually click to buy")
    parser.add_argument("--ocr-only", action="store_true", help="Use OCR only")
    parser.add_argument("--template-only", action="store_true", help="Use template only")
    args = parser.parse_args()
    
    print("=" * 60)
    print(" TFT Shop Detection Test")
    print("=" * 60)
    
    # Load comp
    try:
        comp = config.load_comp(args.comp)
        print(f"\n[OK] Comp: {comp['name']}")
    except Exception as e:
        print(f"[ERR] Load comp failed: {e}")
        return
    
    # Load templates
    allowed_names = set(comp.get("champions", []))
    templates = vision_core.load_champion_templates("assets/champions", allowed_names=allowed_names)
    print(f"[OK] Templates: {len(templates)}/{len(allowed_names)}")
    
    # Load OCR
    reader = None
    if not args.template_only and HAS_OCR:
        print("Loading EasyOCR...")
        reader = easyocr.Reader(['en'], gpu=False, verbose=False)
        print("[OK] EasyOCR loaded")
    
    # Wait for user
    print("\n" + "=" * 60)
    print(" CHUP MAN HINH TRONG 3 GIAY...")
    print("=" * 60)
    print("  Dam bao dang o SHOP PHASE (planning)")
    for i in range(3, 0, -1):
        print(f"  {i}...")
        time.sleep(1)
    
    # Capture
    with mss() as sct:
        screenshot = np.array(sct.grab(sct.monitors[1]))
    
    print(f"\n[OK] Screenshot: {screenshot.shape}")
    
    # Show shop regions
    capture_shop_regions(screenshot, save_debug=True)
    
    # Print calibration info
    print("\n" + "=" * 60)
    print("CALIBRATION INFO")
    print("=" * 60)
    cal_status = brd.get_calibration_status()
    print(f"  Active: {cal_status['active']}")
    print(f"  Resolution: {cal_status['resolution']}")
    print(f"  Shop slots: {brd.SHOP_SLOTS}")
    
    # Detect with OCR
    ocr_results = [None] * 5  # Default to 5 None slots
    if not args.template_only and reader:
        ocr_results = detect_shop_with_ocr(screenshot, reader) or [None] * 5

    # Detect with templates
    tpl_results = [None] * 5  # Default to 5 None slots
    if not args.ocr_only:
        tpl_results = detect_shop_with_templates(screenshot, templates) or [None] * 5

    # Use OCR if available, else templates
    final_results = ocr_results if (not args.template_only and reader) else tpl_results
    
    # Test buy
    print("\n" + "=" * 60)
    print(f"DEBUG: args.buy = {args.buy}")
    print(f"DEBUG: dry_run = {not args.buy}")
    print(f"DEBUG: final_results = {final_results}")
    print("=" * 60)

    test_buy(final_results, comp, dry_run=not args.buy)

    # Summary
    detected = sum(1 for r in (final_results or []) if r)
    print("\n" + "=" * 60)
    print(f" SUMMARY: {detected}/5 slots detected")
    print("=" * 60)

    if detected == 0:
        print("\n[WARN] KHONG DETECT DUOC TUONG NAO!")
        print("\nTroubleshooting:")
        print("  1. Dam bao dang o planning phase (co shop 5 tuong)")
        print("  2. Check debug images trong debug_frames/")
        print("  3. Neu OCR fail: check name_coords.py toa do")
        print("  4. Neu template fail: check assets/champions/ co du file")


if __name__ == "__main__":
    main()
