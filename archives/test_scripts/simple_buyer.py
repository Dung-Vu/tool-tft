"""
TFT Bot - Simple Shop Buyer

Chỉ làm 1 việc: Khi thấy champion trong shop mà match comp → tự động mua.

Usage:
    python simple_buyer.py --comp comps/test_1cost.json

Hotkeys:
    ESC - Thoát
    SPACE - Manual scan (hiển thị shop)
    R - Reroll shop
"""
from __future__ import annotations

import argparse
import keyboard
import time
import os
import numpy as np
from mss import mss

import cv2
import board as brd
import config
import vision_core
import input_handler as inp

DEFAULT_COMP = "comps/test_1cost.json"
SCAN_INTERVAL = 0.8  # seconds between auto scans
AUTO_BUY_THRESHOLD = 0.45
MANUAL_SCAN_THRESHOLD = 0.40

# Crop half-dimensions around each shop slot center
CROP_HALF_W = 75
CROP_HALF_H = 65

# Template scales to try (template shrinks to find best fit in crop)
TEMPLATE_SCALES = (1.0, 0.9, 0.8, 0.7, 0.6)


def _match_template_in_crop(crop: np.ndarray, template: np.ndarray) -> float:
    """Sliding-window template match at multiple scales. Returns best score."""
    best_score = 0.0
    crop_h, crop_w = crop.shape[:2]

    for scale in TEMPLATE_SCALES:
        tpl_h = max(8, int(template.shape[0] * scale))
        tpl_w = max(8, int(template.shape[1] * scale))
        scaled = cv2.resize(template, (tpl_w, tpl_h), interpolation=cv2.INTER_LINEAR)

        # Template must be smaller than crop for matchTemplate to work
        if scaled.shape[0] > crop_h or scaled.shape[1] > crop_w:
            continue

        result = cv2.matchTemplate(crop, scaled, cv2.TM_CCOEFF_NORMED)
        _, max_val, _, _ = cv2.minMaxLoc(result)
        if max_val > best_score:
            best_score = max_val

    return best_score


def scan_single_slot(frame, slot_idx, champion_templates, comp_champs, save_debug=False):
    """Scan ONE shop slot. Returns (best_name, best_score, all_scores)."""
    slot_x, slot_y = brd.SHOP_SLOTS[slot_idx]

    x1 = max(0, slot_x - CROP_HALF_W)
    y1 = max(0, slot_y - CROP_HALF_H)
    x2 = min(frame.shape[1], slot_x + CROP_HALF_W)
    y2 = min(frame.shape[0], slot_y + CROP_HALF_H)
    crop = frame[y1:y2, x1:x2]

    if crop.size == 0:
        return None, 0.0, []

    if save_debug:
        debug_dir = "debug_frames"
        os.makedirs(debug_dir, exist_ok=True)
        cv2.imwrite(f"{debug_dir}/slot{slot_idx}_crop.png", crop)

    all_scores: list[tuple[str, float]] = []
    best_name = None
    best_score = 0.0

    for champ_name in comp_champs:
        template = champion_templates.get(champ_name)
        if template is None:
            continue

        score = _match_template_in_crop(crop, template)
        all_scores.append((champ_name, score))

        if score > best_score:
            best_score = score
            best_name = champ_name

    return best_name, best_score, all_scores


def scan_shop(frame, champion_templates, comp, threshold=0.40, verbose=False):
    """Scan all 5 shop slots. Returns list of (slot_idx, champ_name, conf)."""
    comp_champs = set(comp["champions"])
    results = []

    if verbose:
        print(f"\n  Scanning 5 shop slots (threshold: {threshold}):")

    for slot_idx in range(5):
        slot_x, slot_y = brd.SHOP_SLOTS[slot_idx]
        champ, conf, all_scores = scan_single_slot(frame, slot_idx, champion_templates, comp_champs, save_debug=verbose)

        if verbose and all_scores:
            top3 = sorted(all_scores, key=lambda x: x[1], reverse=True)[:3]
            print(f"    Slot {slot_idx} ({slot_x},{slot_y}): best={champ} ({conf:.3f}), top3={top3}")

        if champ and conf >= threshold:
            results.append((slot_idx, champ, conf))

    return results


def buy_champions(shop_results):
    """Click to buy champions from shop results."""
    bought = []
    for slot_idx, champ_name, confidence in shop_results:
        slot_x, slot_y = brd.SHOP_SLOTS[slot_idx]
        print(f"  [BUY] {champ_name} slot {slot_idx} conf={confidence:.3f}")
        inp.click(slot_x, slot_y)
        time.sleep(0.25)
        bought.append(champ_name)
    return bought


def main():
    parser = argparse.ArgumentParser(description="TFT Simple Shop Buyer")
    parser.add_argument("--comp", default=DEFAULT_COMP, help="Comp JSON file")
    parser.add_argument("--dry-run", action="store_true", help="Don't actually click")
    args = parser.parse_args()

    print("=" * 60)
    print(" TFT Simple Shop Buyer")
    print("=" * 60)

    # Load comp
    try:
        comp = config.load_comp(args.comp)
        print(f"\nComp: {comp['name']}")
        print(f"Champions: {comp['champions']}")
        print(f"Carry: {comp['carry']}")
    except Exception as e:
        print(f"Error loading comp: {e}")
        return

    # Load only the templates we need
    comp_champs = set(comp["champions"])
    all_templates = vision_core.load_champion_templates("assets/champions")
    champion_templates = {k: v for k, v in all_templates.items() if k in comp_champs}
    print(f"Loaded {len(champion_templates)}/{len(comp_champs)} comp champion templates")

    missing = comp_champs - set(champion_templates.keys())
    if missing:
        print(f"  WARNING: Missing templates for: {missing}")

    inp.set_dry_run(args.dry_run, verbose=True)
    print(f"Input mode: {'DRY-RUN' if inp.is_dry_run() else 'LIVE'}")
    print(f"Shop slots: {brd.SHOP_SLOTS}")

    print("\n" + "=" * 60)
    print("Controls:  ESC=Quit | SPACE=Manual scan (verbose) | R=Reroll")
    print("=" * 60)
    print("\n[!] IMPORTANT: TFT must be visible on screen for detection to work!")
    print("    Bot captures the full screen - game must not be minimized/hidden.\n")
    print("Monitoring shop... (silent when no comp champion found)")
    print("Press SPACE for manual scan with debug output.\n")

    with mss() as sct:
        monitor = sct.monitors[1]
        last_auto_scan = 0

        while True:
            if keyboard.is_pressed("esc"):
                print("\nQuitting...")
                break

            screenshot = np.array(sct.grab(monitor))
            frame = cv2.cvtColor(screenshot, cv2.COLOR_BGRA2BGR)

            # Manual scan on SPACE
            if keyboard.is_pressed("space"):
                while keyboard.is_pressed("space"):
                    time.sleep(0.05)
                time.sleep(0.1)

                print(f"\n[{time.strftime('%H:%M:%S')}] Manual scan")
                shop_results = scan_shop(frame, champion_templates, comp, threshold=MANUAL_SCAN_THRESHOLD, verbose=True)

                if shop_results:
                    print(f"  → Found {len(shop_results)} matches")
                    if not args.dry_run:
                        buy_champions(shop_results)
                    else:
                        print("  [DRY-RUN] Press ENTER to buy")
                        input()
                        buy_champions(shop_results)
                else:
                    print("  → No matching champions found")

            # Auto scan every SCAN_INTERVAL seconds
            current_time = time.time()
            if current_time - last_auto_scan >= SCAN_INTERVAL:
                last_auto_scan = current_time
                shop_results = scan_shop(frame, champion_templates, comp, threshold=AUTO_BUY_THRESHOLD)

                if shop_results and not args.dry_run:
                    print(f"\n[{time.strftime('%H:%M:%S')}] Auto buy: {[c for _, c, _ in shop_results]}")
                    buy_champions(shop_results)

            # Handle R for reroll
            if keyboard.is_pressed("r"):
                while keyboard.is_pressed("r"):
                    time.sleep(0.05)
                print(f"\n[{time.strftime('%H:%M:%S')}] Reroll")
                inp.press_key("d")
                time.sleep(0.3)

            time.sleep(0.1)


if __name__ == "__main__":
    main()
