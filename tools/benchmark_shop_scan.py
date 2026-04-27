"""Capture and benchmark the balanced shop scanner on live TFT frames."""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

import cv2
import numpy as np
from mss import mss

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import config
import vision_core as vision


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Benchmark live TFT shop scan frames")
    parser.add_argument("--frames", type=int, default=30, help="Number of shop frames to capture")
    parser.add_argument("--interval", type=float, default=0.10, help="Seconds between captures")
    parser.add_argument("--comp", default="comps/custom_comp.json", help="Comp file for fallback targets")
    parser.add_argument("--buy-rules", default="comps/buy_rules.json", help="Buy-rules JSON path")
    parser.add_argument("--sync-ocr", action="store_true", help="Run OCR synchronously for diagnostics")
    parser.add_argument("--save-dir", default="debug_frames/shop_scan_benchmark", help="Output folder")
    return parser


def create_ocr_reader():
    try:
        import easyocr

        return easyocr.Reader(["en"], gpu=False, verbose=False)
    except Exception as exc:
        print(f"EasyOCR unavailable: {exc}")
        return None


def load_targets(comp_path: str, buy_rules_path: str) -> tuple[list[str], set[str]]:
    comp = config.load_comp(comp_path)
    rules = None
    if buy_rules_path and buy_rules_path.lower() not in {"off", "none", "disable"} and os.path.exists(buy_rules_path):
        rules = config.load_buy_rules(buy_rules_path)
    return config.resolve_buy_targets(comp, rules)


def shop_capture_region(active_region: dict[str, int]) -> tuple[dict[str, int], tuple[int, int]]:
    region = vision.get_shop_region()
    left = int(active_region["left"] + region["left"])
    top = int(active_region["top"] + region["top"])
    return (
        {
            "left": left,
            "top": top,
            "width": int(region["width"]),
            "height": int(region["height"]),
        },
        (left, top),
    )


def top_template_scores(
    screenshot: np.ndarray,
    templates: dict[str, np.ndarray],
    buy_priority: list[str],
    frame_origin: tuple[int, int],
) -> list[dict[str, object]]:
    selected = {
        name: templates[name]
        for name in buy_priority[: vision.FAST_TARGET_TEMPLATE_MAX_COUNT]
        if name in templates
    }
    rows: list[dict[str, object]] = []
    for slot_idx, (slot_x, slot_y) in enumerate(vision.brd.SHOP_SLOTS[:5]):
        crop = vision._crop_region(screenshot, slot_x, slot_y, half_w=70, half_h=50, frame_origin=frame_origin)
        scores = vision._rank_name_matches_in_crop(crop, selected, scales=vision.FAST_TARGET_TEMPLATE_SCALES)[:3]
        rows.append(
            {
                "slot": slot_idx,
                "top_scores": [{"name": name, "score": score} for name, score in scores],
            }
        )
    return rows


def main() -> int:
    args = build_arg_parser().parse_args()
    save_dir = Path(args.save_dir)
    save_dir.mkdir(parents=True, exist_ok=True)

    buy_priority, buy_targets = load_targets(args.comp, args.buy_rules)
    templates = vision.load_champion_templates("assets/champions")
    ocr_reader = create_ocr_reader() if args.sync_ocr else None

    results: list[dict[str, object]] = []
    with mss() as sct:
        active_region = dict(sct.monitors[1])
        capture_region, frame_origin = shop_capture_region(active_region)
        for frame_idx in range(max(1, args.frames)):
            started_at = time.perf_counter()
            screenshot = np.array(sct.grab(capture_region))
            details = vision.read_shop_details(
                screenshot,
                templates,
                frame_origin=frame_origin,
                use_ocr=ocr_reader is not None,
                ocr_reader=ocr_reader,
                buy_targets=buy_targets,
                buy_priority=buy_priority,
                async_ocr=not args.sync_ocr,
            )
            elapsed_ms = (time.perf_counter() - started_at) * 1000.0
            image_path = save_dir / f"shop_{frame_idx:03d}.png"
            cv2.imwrite(str(image_path), vision._ensure_bgr(screenshot))
            frame_result = {
                "frame": frame_idx,
                "scan_ms": round(elapsed_ms, 2),
                "signature": details[0].signature if details else "",
                "slots": [
                    {
                        "slot": detail.slot,
                        "name": detail.name,
                        "cost": detail.cost,
                        "source": detail.source,
                        "confidence": round(detail.confidence, 4),
                        "margin": round(detail.margin, 4),
                    }
                    for detail in details
                ],
                "template_scores": top_template_scores(screenshot, templates, buy_priority, frame_origin),
            }
            results.append(frame_result)
            print(json.dumps(frame_result, ensure_ascii=True))
            time.sleep(max(0.0, args.interval))

    summary_path = save_dir / "summary.json"
    summary_path.write_text(json.dumps(results, indent=2, ensure_ascii=True), encoding="utf-8")
    print(f"Wrote {summary_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
