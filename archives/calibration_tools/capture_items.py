"""
TFT Bot — Item component capture tool.

Workflow:
1. Put components on the item bench in TFT.
2. Press SPACE to capture the current item bench.
3. Name each occupied slot using the exact component names below.
4. Images are saved to assets/items/components/.

Suggested names:
    BFSword, RecurveBow, NeedlesslyLargeRod, Tear,
    ChainVest, NegatronCloak, GiantsBelt, SparringGloves,
    Spatula, FryingPan
"""

from __future__ import annotations

import argparse
import os
import time

import cv2
import keyboard
import numpy as np
from mss import mss

import board as brd
from item_data import (
    ITEM_COMPONENTS,
    build_item_template_manifest,
    get_missing_item_templates,
    normalize_item_name,
    write_item_template_manifest,
)
import vision


OUTPUT_DIR = os.path.join("assets", "items", "components")


def _crop_item_slot(frame_bgr: np.ndarray, slot_index: int) -> np.ndarray:
    center_x, center_y = brd.get_item_bench_slot_center(slot_index)
    half_size = 24
    x1 = max(0, center_x - half_size)
    y1 = max(0, center_y - half_size)
    x2 = min(frame_bgr.shape[1], center_x + half_size)
    y2 = min(frame_bgr.shape[0], center_y + half_size)
    return frame_bgr[y1:y2, x1:x2]


def _current_template_names() -> list[str]:
    return sorted(
        os.path.splitext(filename)[0]
        for filename in os.listdir(OUTPUT_DIR)
        if filename.lower().endswith(".png")
    )


def _print_coverage() -> None:
    template_names = _current_template_names()
    manifest = build_item_template_manifest(template_names)
    manifest_path = write_item_template_manifest(OUTPUT_DIR, template_names)
    print(
        f"Coverage: {manifest['coverage_count']}/{len(ITEM_COMPONENTS)} | "
        f"Missing: {manifest['missing_templates'] or 'none'}"
    )
    print(f"Manifest: {manifest_path}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Capture TFT item component templates")
    parser.add_argument("--report", action="store_true", help="Print current template coverage and exit")
    args = parser.parse_args()

    print("=" * 60)
    print("TFT Item Component Capture Tool")
    print("=" * 60)
    print()
    print("Known component names:")
    print("  " + ", ".join(ITEM_COMPONENTS))
    print()
    print("Huong dan:")
    print("  1. Mo TFT va dat item components len item bench")
    print("  2. Nhan SPACE de capture")
    print("  3. Dat ten cho tung slot dang co item")
    print("  4. Nhan ESC de thoat")
    print()

    os.makedirs(OUTPUT_DIR, exist_ok=True)
    existing = sorted(filename for filename in os.listdir(OUTPUT_DIR) if filename.lower().endswith(".png"))
    if existing:
        print(f"Da co {len(existing)} item templates: {existing}")
        missing_templates = get_missing_item_templates([os.path.splitext(name)[0] for name in existing])
        if missing_templates:
            print(f"Con thieu: {missing_templates}")
        print()

    if args.report:
        _print_coverage()
        return

    with mss() as sct:
        monitor = sct.monitors[1]
        print("San sang. Nhan SPACE khi item bench dang hien.")

        while True:
            if keyboard.is_pressed("esc"):
                print("\nThoat capture tool.")
                cv2.destroyAllWindows()
                break

            if keyboard.is_pressed("space"):
                while keyboard.is_pressed("space"):
                    pass

                screenshot = np.array(sct.grab(monitor))
                frame_bgr = cv2.cvtColor(screenshot, cv2.COLOR_BGRA2BGR)
                item_slots = vision.detect_item_bench(screenshot)
                occupied_slots = [slot for slot in item_slots if slot.occupied]

                if not occupied_slots:
                    print("Khong detect duoc item nao tren item bench. Thu calibrate lai item bench region.")
                    continue

                print(f"\nDetect {len(occupied_slots)} occupied item slots.")
                for slot in occupied_slots:
                    crop = _crop_item_slot(frame_bgr, slot.slot_index)
                    window_name = f"Item Slot {slot.slot_index}"
                    cv2.imshow(window_name, cv2.resize(crop, (192, 192), interpolation=cv2.INTER_NEAREST))
                    cv2.waitKey(300)

                    suggested_name = slot.name or ""
                    prompt = f"  Slot {slot.slot_index} - ten component"
                    if suggested_name:
                        prompt += f" [{suggested_name}]"
                    prompt += " (Enter de dung goi y/bo qua): "
                    component_name = input(prompt).strip()
                    cv2.destroyWindow(window_name)

                    if not component_name and suggested_name:
                        component_name = suggested_name

                    if not component_name:
                        print(f"    Skip slot {slot.slot_index}")
                        continue

                    normalized_name = normalize_item_name(component_name)

                    if normalized_name not in ITEM_COMPONENTS:
                        print("    Warning: ten nay khong nam trong danh sach known components, van se luu file.")

                    filepath = os.path.join(OUTPUT_DIR, f"{normalized_name or component_name}.png")
                    cv2.imwrite(filepath, crop)
                    print(f"    Saved: {filepath}")

                cv2.destroyAllWindows()
                _print_coverage()
                print("Capture xong. Doi item moi roi nhan SPACE tiep neu can.\n")

            time.sleep(0.05)


if __name__ == "__main__":
    main()