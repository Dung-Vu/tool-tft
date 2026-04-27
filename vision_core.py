"""
TFT Bot — Computer Vision Module (V5)

Features:
- Snapshot-based UI capture for phase detection
- OCR helpers for gold / level / HP / stage / timer
- Shop, bench, board, and item bench scanning
- Template matching for champions and optional item components
- Debug frame auto-save

Resolution: 1920x1080 (Borderless Windowed)
"""

from __future__ import annotations

import ctypes
import ctypes.wintypes
import difflib
import hashlib
import importlib.util
import json
import logging
import os
import re
import threading
import time
from concurrent.futures import Future, ThreadPoolExecutor

import cv2
import numpy as np

import board as brd
import config
from bot_types import BoardUnitVision, GamePhase, ShopSlotVision, UISnapshot

logger = logging.getLogger(__name__)

COST_COLORS_BGR = {
    1: (128, 128, 128),
    2: (0, 180, 0),
    3: (200, 100, 0),
    4: (180, 0, 180),
    5: (0, 200, 255),
}

THRESHOLD_CHAMPION_MATCH = 0.60  # Minimum confidence for champion detection
THRESHOLD_ITEM_MATCH = 0.46  # Minimum confidence for item detection
THRESHOLD_DIGIT_MATCH = 0.36  # Minimum confidence for digit OCR
THRESHOLD_ACCEPT_BUTTON = 0.8  # Minimum confidence for accept button detection
FAST_TARGET_TEMPLATE_MAX_COUNT = 8
FAST_TARGET_TEMPLATE_THRESHOLD = 0.34
FAST_TARGET_SINGLE_TEMPLATE_THRESHOLD = 0.34
FAST_TARGET_TEMPLATE_MARGIN = 0.06
FAST_TARGET_TEMPLATE_SCALES = (1.0, 0.95, 0.9, 0.85, 0.8)
FAST_TARGET_TEMPLATE_SCAN_REGIONS = (
    (-70, 100, 75),  # champion portrait area above the click/name center
    (-45, 95, 70),
    (0, 70, 50),
)
FAST_TARGET_NAME_TEMPLATE_THRESHOLD = 0.62
FAST_TARGET_NAME_TEMPLATE_MARGIN = 0.12
FAST_TARGET_NAME_TEMPLATE_FONT_SCALES = (0.40, 0.44, 0.48, 0.52, 0.56, 0.60)
MAX_OCR_IN_FLIGHT = 1
OCR_MIN_INTERVAL_SECONDS = 0.25
SHOP_SCAN_RESULT_TTL_SECONDS = 1.50
SHOP_PHASE_REUSE_SECONDS = 0.75
PHASE_OCR_REUSE_SECONDS = 0.75
OCR_MIN_NAME_CONFIDENCE = 0.46
OCR_FUZZY_MIN_CONFIDENCE = 0.58
OCR_STRONG_CONFIDENCE = 0.72

MIN_REGION_VARIANCE = 320.0  # Minimum variance for occupied region
MIN_REGION_SATURATION = 18.0  # Minimum saturation for occupied region
MIN_REGION_BRIGHTNESS = 30.0  # Minimum brightness for occupied region

BOARD_MIN_VARIANCE = 620.0
BOARD_MIN_SATURATION = 16.0
BOARD_MIN_BRIGHTNESS = 28.0

CAROUSEL_MIN_BRIGHTNESS = 85
CAROUSEL_MIN_SATURATION = 45
CAROUSEL_MIN_GOLD_RATIO = 0.025

DEBUG_DIR = "debug_frames"

_digit_template_cache: dict[str, dict[int, np.ndarray]] = {}
_scaled_template_cache: dict[tuple[int, float], np.ndarray] = {}
_filtered_template_cache: dict[tuple[int, tuple[str, ...]], dict[str, np.ndarray]] = {}
_fast_target_template_cache: dict[tuple[int, tuple[str, ...]], dict[str, np.ndarray]] = {}
_rendered_name_template_cache: dict[str, list[np.ndarray]] = {}
_allowed_name_lookup_cache: dict[tuple[str, ...], dict[str, str]] = {}
_shop_name_regions_cache: tuple[int, list[tuple[int, int, int, int]] | None] | None = None
_shop_ocr_executor: ThreadPoolExecutor | None = None
_shop_ocr_lock = threading.Lock()
_shop_ocr_inflight: dict[tuple[str, tuple[str, ...], bool], Future[list[ShopSlotVision]]] = {}
_shop_ocr_cache: dict[tuple[str, tuple[str, ...], bool], tuple[float, list[ShopSlotVision]]] = {}
_shop_ocr_last_submit_at = 0.0
_champion_name_lookup_lower = {
    champion_name.lower(): champion_name
    for champion_name in config.CHAMPION_COSTS
}


def _to_local_point(point: tuple[int, int], frame_origin: tuple[int, int] = (0, 0)) -> tuple[int, int]:
    return (int(point[0] - frame_origin[0]), int(point[1] - frame_origin[1]))


def _to_local_region(
    region: tuple[int, int, int, int],
    frame_origin: tuple[int, int] = (0, 0),
) -> tuple[int, int, int, int]:
    return (
        int(region[0] - frame_origin[0]),
        int(region[1] - frame_origin[1]),
        int(region[2]),
        int(region[3]),
    )


def _ensure_bgr(screenshot_img: np.ndarray) -> np.ndarray:
    if len(screenshot_img.shape) == 3 and screenshot_img.shape[2] == 4:
        return cv2.cvtColor(screenshot_img, cv2.COLOR_BGRA2BGR)
    return screenshot_img


def _prepare_template_image(template_img: np.ndarray | None) -> np.ndarray | None:
    if template_img is None:
        return None

    if len(template_img.shape) == 2:
        return cv2.cvtColor(template_img, cv2.COLOR_GRAY2BGR)

    if template_img.shape[2] == 4:
        alpha = template_img[:, :, 3]
        bgr = template_img[:, :, :3]
        mask = (alpha > 0).astype(np.uint8)
        nonzero = cv2.findNonZero(mask)
        if nonzero is not None:
            x, y, width, height = cv2.boundingRect(nonzero)
            bgr = bgr[y:y + height, x:x + width]
            alpha = alpha[y:y + height, x:x + width]

        alpha_float = (alpha.astype(np.float32) / 255.0)[:, :, None]
        bgr = (bgr.astype(np.float32) * alpha_float).astype(np.uint8)
        return bgr

    return template_img[:, :, :3]


def _normalized_gray(image: np.ndarray) -> np.ndarray:
    gray = cv2.cvtColor(_ensure_bgr(image), cv2.COLOR_BGR2GRAY)
    gray = cv2.GaussianBlur(gray, (3, 3), 0)
    return cv2.equalizeHist(gray)


def _edge_image(image: np.ndarray) -> np.ndarray:
    gray = image if len(image.shape) == 2 else _normalized_gray(image)
    return cv2.Canny(gray, 60, 140)


def _region_stats(crop: np.ndarray) -> dict[str, float]:
    if crop.size == 0:
        return {"brightness": 0.0, "saturation": 0.0, "variance": 0.0}

    crop_bgr = _ensure_bgr(crop)
    gray = cv2.cvtColor(crop_bgr, cv2.COLOR_BGR2GRAY)
    hsv = cv2.cvtColor(crop_bgr, cv2.COLOR_BGR2HSV)
    return {
        "brightness": round(float(np.mean(hsv[:, :, 2])), 2),
        "saturation": round(float(np.mean(hsv[:, :, 1])), 2),
        "variance": round(float(np.var(gray)), 2),
    }


def _confidence_band(confidence: float) -> str:
    if confidence >= 0.78:
        return "strong"
    if confidence >= 0.6:
        return "ok"
    if confidence >= 0.45:
        return "weak"
    return "low"


def _log_debug(message: str) -> None:
    logger.debug(message)


def _rank_name_matches_in_crop(
    crop: np.ndarray,
    templates: dict[str, np.ndarray],
    scales: tuple[float, ...],
    method: str = "default",
) -> list[tuple[str, float]]:
    if crop.size == 0 or not templates:
        return []

    crop = _ensure_bgr(crop)
    crop_gray = _normalized_gray(crop) if method == "item" else None
    crop_edges = _edge_image(crop_gray) if method == "item" else None
    ranked_scores: list[tuple[str, float]] = []

    for name, template in templates.items():
        best_score = 0.0
        fit_scale = min(
            1.0,
            float(crop.shape[1]) / float(template.shape[1]),
            float(crop.shape[0]) / float(template.shape[0]),
        )
        scale_candidates = list(scales)
        if fit_scale > 0.0 and all(abs(fit_scale - scale) > 0.02 for scale in scale_candidates):
            scale_candidates.append(fit_scale)

        for scale in scale_candidates:
            if scale == 1.0:
                scaled_template = template
            else:
                scaled_template = _get_scaled_template(template, scale)

            if scaled_template.shape[0] > crop.shape[0] or scaled_template.shape[1] > crop.shape[1]:
                continue

            if method == "item":
                template_gray = _normalized_gray(scaled_template)
                template_edges = _edge_image(template_gray)

                gray_result = cv2.matchTemplate(crop_gray, template_gray, cv2.TM_CCOEFF_NORMED)
                edge_result = cv2.matchTemplate(crop_edges, template_edges, cv2.TM_CCOEFF_NORMED)
                _gray_min, gray_max, _gray_min_loc, _gray_max_loc = cv2.minMaxLoc(gray_result)
                _edge_min, edge_max, _edge_min_loc, _edge_max_loc = cv2.minMaxLoc(edge_result)
                score = (gray_max * 0.42) + (edge_max * 0.58)
            else:
                result = cv2.matchTemplate(crop, scaled_template, cv2.TM_CCOEFF_NORMED)
                _min_val, max_val, _min_loc, _max_loc = cv2.minMaxLoc(result)
                score = max_val

            if score > best_score:
                best_score = float(score)

        ranked_scores.append((name, round(best_score, 4)))

    ranked_scores.sort(key=lambda entry: entry[1], reverse=True)
    return ranked_scores


def _get_scaled_template(template: np.ndarray, scale: float) -> np.ndarray:
    if scale == 1.0:
        return template

    cache_key = (id(template), float(scale))
    cached = _scaled_template_cache.get(cache_key)
    if cached is not None:
        return cached

    new_w = max(10, int(template.shape[1] * scale))
    new_h = max(10, int(template.shape[0] * scale))
    scaled_template = cv2.resize(template, (new_w, new_h), interpolation=cv2.INTER_LINEAR)
    _scaled_template_cache[cache_key] = scaled_template
    return scaled_template


def _filter_champion_templates(
    champion_templates: dict[str, np.ndarray],
    buy_targets: set[str] | None,
) -> dict[str, np.ndarray]:
    if not buy_targets:
        return champion_templates

    available_targets = tuple(sorted(name for name in buy_targets if name in champion_templates))
    if not available_targets:
        return champion_templates

    cache_key = (id(champion_templates), available_targets)
    cached = _filtered_template_cache.get(cache_key)
    if cached is not None:
        return cached

    filtered_templates = {name: champion_templates[name] for name in available_targets}
    _filtered_template_cache[cache_key] = filtered_templates
    return filtered_templates


def _ordered_buy_targets(
    buy_targets: set[str] | None,
    buy_priority: list[str] | tuple[str, ...] | None = None,
) -> list[str]:
    if not buy_targets:
        return []

    normalized_targets = {
        config.normalize_champion_name(champion_name)
        for champion_name in buy_targets
        if config.normalize_champion_name(champion_name)
    }
    ordered: list[str] = []
    for champion_name in buy_priority or ():
        normalized_name = config.normalize_champion_name(champion_name)
        if normalized_name in normalized_targets and normalized_name not in ordered:
            ordered.append(normalized_name)

    for champion_name in sorted(normalized_targets):
        if champion_name not in ordered:
            ordered.append(champion_name)

    return ordered


def _select_fast_target_templates(
    champion_templates: dict[str, np.ndarray],
    buy_targets: set[str] | None,
    buy_priority: list[str] | tuple[str, ...] | None = None,
) -> dict[str, np.ndarray]:
    ordered_targets = _ordered_buy_targets(buy_targets, buy_priority)[:FAST_TARGET_TEMPLATE_MAX_COUNT]
    if not ordered_targets:
        return {}

    cache_key = (id(champion_templates), tuple(ordered_targets))
    cached = _fast_target_template_cache.get(cache_key)
    if cached is not None:
        return cached

    selected: dict[str, np.ndarray] = {}
    for champion_name in ordered_targets:
        template = champion_templates.get(champion_name)
        if template is not None:
            selected[champion_name] = template

    _fast_target_template_cache[cache_key] = selected
    return selected


def _empty_shop_details(signature: str = "") -> list[ShopSlotVision]:
    return [ShopSlotVision(slot=slot_idx, signature=signature) for slot_idx in range(5)]


def _render_name_templates(champion_name: str) -> list[np.ndarray]:
    cached = _rendered_name_template_cache.get(champion_name)
    if cached is not None:
        return cached

    templates: list[np.ndarray] = []
    for font_scale in FAST_TARGET_NAME_TEMPLATE_FONT_SCALES:
        (text_w, text_h), baseline = cv2.getTextSize(
            champion_name,
            cv2.FONT_HERSHEY_SIMPLEX,
            font_scale,
            1,
        )
        template = np.zeros((text_h + baseline + 4, text_w + 4), dtype=np.uint8)
        cv2.putText(
            template,
            champion_name,
            (2, text_h + 2),
            cv2.FONT_HERSHEY_SIMPLEX,
            font_scale,
            255,
            1,
            cv2.LINE_AA,
        )
        templates.append(template)

    _rendered_name_template_cache[champion_name] = templates
    return templates


def _match_rendered_name(crop: np.ndarray, champion_name: str) -> float:
    if crop.size == 0:
        return 0.0

    gray_crop = cv2.cvtColor(_ensure_bgr(crop), cv2.COLOR_BGR2GRAY)
    best_score = 0.0
    for template in _render_name_templates(champion_name):
        if template.shape[0] > gray_crop.shape[0] or template.shape[1] > gray_crop.shape[1]:
            continue
        result = cv2.matchTemplate(gray_crop, template, cv2.TM_CCOEFF_NORMED)
        _min_val, max_val, _min_loc, _max_loc = cv2.minMaxLoc(result)
        if max_val > best_score:
            best_score = float(max_val)
    return best_score


def _read_shop_with_name_template_details(
    screenshot_img: np.ndarray,
    buy_targets: set[str] | None,
    buy_priority: list[str] | tuple[str, ...] | None = None,
    frame_origin: tuple[int, int] = (0, 0),
    signature: str = "",
) -> list[ShopSlotVision]:
    ordered_targets = _ordered_buy_targets(buy_targets, buy_priority)
    details = _empty_shop_details(signature)
    if not ordered_targets:
        return details

    name_regions = get_shop_name_regions()
    for slot_idx, region in enumerate(name_regions[:5]):
        crop = _crop_absolute_region(screenshot_img, *region, frame_origin=frame_origin)
        ranked_scores = sorted(
            (
                (champion_name, _match_rendered_name(crop, champion_name))
                for champion_name in ordered_targets
            ),
            key=lambda entry: entry[1],
            reverse=True,
        )
        if not ranked_scores:
            continue

        best_name, best_score = ranked_scores[0]
        second_score = ranked_scores[1][1] if len(ranked_scores) > 1 else 0.0
        margin = float(best_score - second_score)
        if best_score < FAST_TARGET_NAME_TEMPLATE_THRESHOLD:
            continue
        if len(ordered_targets) > 1 and margin < FAST_TARGET_NAME_TEMPLATE_MARGIN:
            continue

        details[slot_idx] = ShopSlotVision(
            slot=slot_idx,
            name=best_name,
            cost=0,
            source="name_template",
            confidence=float(best_score),
            margin=margin if len(ordered_targets) > 1 else float(best_score),
            signature=signature,
        )
    return details


def _clone_shop_details(details: list[ShopSlotVision]) -> list[ShopSlotVision]:
    return [
        ShopSlotVision(
            slot=detail.slot,
            name=detail.name,
            cost=detail.cost,
            source=detail.source,
            confidence=detail.confidence,
            margin=detail.margin,
            signature=detail.signature,
        )
        for detail in details
    ]


def _shop_detail_names(details: list[ShopSlotVision]) -> list[str | None]:
    names = [None] * 5
    for detail in details:
        if 0 <= detail.slot < 5:
            names[detail.slot] = detail.name
    return names


def _merge_shop_details(
    primary: list[ShopSlotVision],
    fallback: list[ShopSlotVision],
) -> list[ShopSlotVision]:
    merged = _clone_shop_details(primary)
    by_slot = {detail.slot: detail for detail in fallback}
    for slot_idx in range(5):
        if merged[slot_idx].name:
            continue
        fallback_detail = by_slot.get(slot_idx)
        if fallback_detail and fallback_detail.name:
            merged[slot_idx] = _clone_shop_details([fallback_detail])[0]
    return merged


def _log_read_shop_perf(
    started_at: float,
    results: list[str | None],
    buy_targets: set[str] | None,
    use_ocr: bool,
) -> None:
    elapsed_ms = (time.perf_counter() - started_at) * 1000.0
    detected_count = sum(1 for champion_name in results if champion_name)
    target_count = len(buy_targets or ())
    if elapsed_ms >= 90.0 or detected_count > 0:
        logger.info(
            "[PERF] read_shop %.1fms detected=%s targets=%s ocr=%s",
            elapsed_ms,
            detected_count,
            target_count,
            use_ocr,
        )


def _read_shop_with_target_template_details(
    screenshot_img: np.ndarray,
    target_templates: dict[str, np.ndarray],
    frame_origin: tuple[int, int] = (0, 0),
    signature: str = "",
) -> list[ShopSlotVision]:
    details = _empty_shop_details(signature)
    if not target_templates:
        return details

    screenshot_img = _ensure_bgr(screenshot_img)
    single_target = len(target_templates) == 1
    score_threshold = FAST_TARGET_SINGLE_TEMPLATE_THRESHOLD if single_target else FAST_TARGET_TEMPLATE_THRESHOLD

    for slot_idx, (slot_x, slot_y) in enumerate(brd.SHOP_SLOTS[:5]):
        ranked_scores: list[tuple[str, float]] = []
        for offset_y, half_w, half_h in FAST_TARGET_TEMPLATE_SCAN_REGIONS:
            crop = _crop_region(
                screenshot_img,
                slot_x,
                slot_y + offset_y,
                half_w=half_w,
                half_h=half_h,
                frame_origin=frame_origin,
            )
            region_scores = _rank_name_matches_in_crop(
                crop,
                target_templates,
                scales=FAST_TARGET_TEMPLATE_SCALES,
            )
            if not region_scores:
                continue
            if not ranked_scores or region_scores[0][1] > ranked_scores[0][1]:
                ranked_scores = region_scores
        if not ranked_scores:
            continue

        best_name, best_score = ranked_scores[0]
        second_score = ranked_scores[1][1] if len(ranked_scores) > 1 else 0.0
        margin = float(best_score - second_score)
        if best_score < score_threshold:
            continue
        if not single_target and margin < FAST_TARGET_TEMPLATE_MARGIN:
            continue

        details[slot_idx] = ShopSlotVision(
            slot=slot_idx,
            name=best_name,
            cost=0,
            source="target_template",
            confidence=float(best_score),
            margin=margin if not single_target else float(best_score),
            signature=signature,
        )

    return details


def _read_shop_with_target_templates(
    screenshot_img: np.ndarray,
    filtered_templates: dict[str, np.ndarray],
    frame_origin: tuple[int, int] = (0, 0),
) -> list[str | None]:
    details = _read_shop_with_target_template_details(
        screenshot_img,
        filtered_templates,
        frame_origin=frame_origin,
    )
    return _shop_detail_names(details)


def _get_allowed_name_lookup(allowed_names: set[str] | None) -> dict[str, str]:
    if not allowed_names:
        return {}

    signature = tuple(sorted(allowed_names))
    cached = _allowed_name_lookup_cache.get(signature)
    if cached is not None:
        return cached

    lookup = {name.lower(): name for name in signature}
    _allowed_name_lookup_cache[signature] = lookup
    return lookup


def _shop_ocr_key(
    signature: str,
    buy_targets: set[str] | None,
    allow_slot_fallback: bool,
) -> tuple[str, tuple[str, ...], bool]:
    return (
        signature,
        tuple(sorted(config.normalize_champion_name(name) for name in (buy_targets or set()))),
        bool(allow_slot_fallback),
    )


def _get_shop_ocr_executor() -> ThreadPoolExecutor:
    global _shop_ocr_executor
    if _shop_ocr_executor is None:
        _shop_ocr_executor = ThreadPoolExecutor(
            max_workers=MAX_OCR_IN_FLIGHT,
            thread_name_prefix="shop-ocr",
        )
    return _shop_ocr_executor


def _consume_completed_shop_ocr_jobs() -> None:
    completed: list[tuple[tuple[str, tuple[str, ...], bool], Future[list[ShopSlotVision]]]] = []
    with _shop_ocr_lock:
        for key, future in list(_shop_ocr_inflight.items()):
            if future.done():
                completed.append((key, future))
                _shop_ocr_inflight.pop(key, None)

    if not completed:
        return

    now = time.monotonic()
    with _shop_ocr_lock:
        for key, future in completed:
            try:
                _shop_ocr_cache[key] = (now, _clone_shop_details(future.result()))
            except Exception as exc:
                logger.debug("Shop OCR background scan failed: %s", exc)


def _get_cached_shop_ocr_details(
    key: tuple[str, tuple[str, ...], bool],
    now: float,
) -> list[ShopSlotVision] | None:
    with _shop_ocr_lock:
        cached = _shop_ocr_cache.get(key)
    if cached is None:
        return None

    cached_at, details = cached
    if (now - cached_at) > SHOP_SCAN_RESULT_TTL_SECONDS:
        return None
    return _clone_shop_details(details)


def _set_cached_shop_ocr_details(
    key: tuple[str, tuple[str, ...], bool],
    details: list[ShopSlotVision],
    now: float | None = None,
) -> None:
    cached_at = time.monotonic() if now is None else now
    with _shop_ocr_lock:
        _shop_ocr_cache[key] = (cached_at, _clone_shop_details(details))


def _schedule_shop_ocr_scan(
    screenshot_img: np.ndarray,
    ocr_reader,
    frame_origin: tuple[int, int],
    buy_targets: set[str] | None,
    allow_slot_fallback: bool,
    signature: str,
) -> None:
    if ocr_reader is None or not signature:
        return

    global _shop_ocr_last_submit_at
    now = time.monotonic()
    key = _shop_ocr_key(signature, buy_targets, allow_slot_fallback)
    with _shop_ocr_lock:
        if key in _shop_ocr_inflight:
            return
        if len(_shop_ocr_inflight) >= MAX_OCR_IN_FLIGHT:
            return
        if (now - _shop_ocr_last_submit_at) < OCR_MIN_INTERVAL_SECONDS:
            return
        _shop_ocr_last_submit_at = now
        image_copy = _ensure_bgr(screenshot_img).copy()
        future = _get_shop_ocr_executor().submit(
            _read_shop_with_ocr_details,
            image_copy,
            ocr_reader,
            frame_origin,
            buy_targets,
            allow_slot_fallback,
            signature,
        )
        _shop_ocr_inflight[key] = future


def reset_shop_ocr_state() -> None:
    """Clear background OCR caches; used by tests and diagnostics."""
    global _shop_ocr_last_submit_at
    with _shop_ocr_lock:
        _shop_ocr_cache.clear()
        _shop_ocr_inflight.clear()
        _shop_ocr_last_submit_at = 0.0


def get_shop_region() -> dict:
    """Get MSS-compatible region dict for JUST the shop area."""
    first_slot = brd.SHOP_SLOTS[0]
    last_slot = brd.SHOP_SLOTS[4]
    return {
        "top": first_slot[1] - 80,
        "left": first_slot[0] - 90,
        "width": (last_slot[0] - first_slot[0]) + 180,
        "height": 160,
    }


def _extract_shop_region_crop(
    screenshot_img: np.ndarray,
    frame_origin: tuple[int, int] = (0, 0),
) -> np.ndarray:
    image = _ensure_bgr(screenshot_img)
    region = get_shop_region()
    local_x, local_y, width, height = _to_local_region(
        (region["left"], region["top"], region["width"], region["height"]),
        frame_origin,
    )
    x1 = max(0, local_x)
    y1 = max(0, local_y)
    x2 = min(image.shape[1], local_x + width)
    y2 = min(image.shape[0], local_y + height)
    if x2 <= x1 or y2 <= y1:
        return image
    return image[y1:y2, x1:x2]


def compute_shop_signature(
    screenshot_img: np.ndarray,
    frame_origin: tuple[int, int] = (0, 0),
) -> str:
    """Return a stable lightweight signature for the visible shop pixels."""
    crop = _extract_shop_region_crop(screenshot_img, frame_origin=frame_origin)
    if crop.size == 0:
        return ""

    gray = cv2.cvtColor(_ensure_bgr(crop), cv2.COLOR_BGR2GRAY)
    small = cv2.resize(gray, (32, 12), interpolation=cv2.INTER_AREA)
    quantized = (small // 16).astype(np.uint8)
    digest = hashlib.blake2b(quantized.tobytes(), digest_size=8).hexdigest()
    mean_value = int(np.mean(gray))
    return f"{crop.shape[1]}x{crop.shape[0]}:{mean_value}:{digest}"


def get_bench_region() -> dict:
    """Get MSS-compatible region dict for JUST the bench area."""
    first_bench = brd.BENCH_SLOTS[0]
    last_bench = brd.BENCH_SLOTS[8]
    return {
        "top": first_bench[1] - 60,
        "left": first_bench[0] - 60,
        "width": (last_bench[0] - first_bench[0]) + 120,
        "height": 120,
    }


def find_template(
    screenshot_img: np.ndarray,
    template_img: np.ndarray,
    threshold: float = 0.8,
) -> tuple[bool, tuple | None]:
    """
    Search for a template image inside a screenshot.
    Returns: (True, (x, y, w, h)) if found, else (False, None)
    """
    if template_img is None:
        return False, None

    screenshot_img = _ensure_bgr(screenshot_img)
    th, tw = template_img.shape[:2]
    if th > screenshot_img.shape[0] or tw > screenshot_img.shape[1]:
        return False, None

    result = cv2.matchTemplate(screenshot_img, template_img, cv2.TM_CCOEFF_NORMED)
    _min_val, max_val, _min_loc, max_loc = cv2.minMaxLoc(result)

    if max_val >= threshold:
        return True, (max_loc[0], max_loc[1], tw, th)

    return False, None


def find_all_templates(
    screenshot_img: np.ndarray,
    template_img: np.ndarray,
    threshold: float = 0.8,
) -> list[tuple[int, int, int, int]]:
    """Find all locations where template matches above threshold with simple NMS."""
    if template_img is None:
        return []

    screenshot_img = _ensure_bgr(screenshot_img)
    th, tw = template_img.shape[:2]
    if th > screenshot_img.shape[0] or tw > screenshot_img.shape[1]:
        return []

    result = cv2.matchTemplate(screenshot_img, template_img, cv2.TM_CCOEFF_NORMED)
    locations = np.where(result >= threshold)
    matches = []

    for pt in zip(*locations[::-1]):
        too_close = False
        for existing in matches:
            if abs(pt[0] - existing[0]) < tw // 2 and abs(pt[1] - existing[1]) < th // 2:
                too_close = True
                break
        if not too_close:
            matches.append((pt[0], pt[1], tw, th))

    return matches


def load_champion_templates(
    champions_dir: str = "assets/champions",
    allowed_names: set[str] | None = None,
) -> dict[str, np.ndarray]:
    """Load all champion template images from the assets folder."""
    templates = {}

    if not os.path.exists(champions_dir):
        logger.warning("Champions directory not found: %s", champions_dir)
        return templates

    for filename in os.listdir(champions_dir):
        if not filename.lower().endswith((".png", ".jpg", ".jpeg")):
            continue
        name = config.normalize_champion_name(os.path.splitext(filename)[0])
        if allowed_names is not None and name not in allowed_names:
            continue
        path = os.path.join(champions_dir, filename)
        img = _prepare_template_image(cv2.imread(path, cv2.IMREAD_UNCHANGED))
        if img is not None:
            templates[name] = img

    if templates:
        logger.info("Loaded %s champion templates", len(templates))
    else:
        logger.warning("No champion templates found in %s", champions_dir)

    return templates


def describe_snapshot(snapshot: UISnapshot) -> str:
    """Build a concise diagnostic string for the latest UI snapshot."""
    shop_bits = []
    for slot_index, champion_name in enumerate(snapshot.shop):
        if not champion_name:
            continue
        cost = snapshot.shop_costs[slot_index] if slot_index < len(snapshot.shop_costs) else 0
        shop_bits.append(f"{slot_index}:{champion_name}/{cost or '?'}g")

    bench_units = [champion for champion in snapshot.bench if champion]
    board_units = [
        f"{unit.name or 'unknown'}@({unit.row},{unit.col})/{unit.star_level}*"
        for unit in snapshot.board_units
    ]

    lines = [
        f"phase={snapshot.phase.value} in_game={snapshot.in_game} carousel={snapshot.carousel_visible}",
        f"stage={snapshot.stage or '?'} timer={snapshot.timer} gold={snapshot.gold} level={snapshot.level} hp={snapshot.hp}",
        f"shop=[{', '.join(shop_bits) if shop_bits else 'none'}]",
        f"bench=[{', '.join(bench_units) if bench_units else 'none'}]",
        f"board=[{', '.join(board_units) if board_units else 'none'}]",
    ]
    return "\n".join(lines)


def get_foreground_window_title() -> str:
    """Return the current foreground window title on Windows."""
    try:
        user32 = ctypes.windll.user32
        hwnd = user32.GetForegroundWindow()
        if not hwnd:
            return ""

        length = user32.GetWindowTextLengthW(hwnd)
        if length <= 0:
            return ""

        buffer = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, buffer, length + 1)
        return buffer.value.strip()
    except Exception:
        return ""


def get_foreground_window_rect() -> tuple[int, int, int, int] | None:
    """Return the current foreground window rect on Windows as (left, top, width, height)."""
    try:
        user32 = ctypes.windll.user32
        hwnd = user32.GetForegroundWindow()
        if not hwnd:
            return None

        rect = ctypes.wintypes.RECT()
        if not user32.GetWindowRect(hwnd, ctypes.byref(rect)):
            return None

        width = int(rect.right - rect.left)
        height = int(rect.bottom - rect.top)
        if width <= 0 or height <= 0:
            return None
        return (int(rect.left), int(rect.top), width, height)
    except Exception:
        return None


def is_probable_tft_window(window_title: str) -> bool:
    """Best-effort check for a foreground TFT/League game window."""
    title = (window_title or "").strip().lower()
    if not title:
        return False
    return any(
        token in title
        for token in (
            "league of legends",
            "teamfight tactics",
            "riot games",
        )
    )


def _analyze_digit_region(
    screenshot_img: np.ndarray,
    region: tuple[int, int, int, int],
    frame_origin: tuple[int, int] = (0, 0),
    template_group: str = "default",
    max_digits: int | None = None,
    stage_format: bool = False,
) -> dict[str, object]:
    image = _ensure_bgr(screenshot_img)
    x, y, w, h = _to_local_region(region, frame_origin)
    crop = image[y:y + h, x:x + w]
    analysis: dict[str, object] = {
        "region": [int(x), int(y), int(w), int(h)],
        "digits": [],
        "value": -1,
        "text": "",
        "candidate_count": 0,
        "accepted_count": 0,
        "candidates": [],
        "stats": _region_stats(crop),
    }
    if crop.size == 0:
        return analysis

    gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
    gray = cv2.resize(gray, None, fx=2.0, fy=2.0, interpolation=cv2.INTER_CUBIC)
    gray = cv2.GaussianBlur(gray, (3, 3), 0)
    _threshold, binary = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    if np.mean(binary == 255) > 0.5:
        binary = cv2.bitwise_not(binary)

    contours, _hierarchy = cv2.findContours(binary, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        return analysis

    height = binary.shape[0]
    digit_boxes = []
    for contour in contours:
        dx, dy, dw, dh = cv2.boundingRect(contour)
        if dh < max(8, int(height * 0.28)) or dw < 3:
            continue
        digit_boxes.append((dx, dy, dw, dh))
    digit_boxes.sort(key=lambda box: box[0])

    templates = _load_digit_templates(template_group)
    if not templates:
        analysis["candidate_count"] = len(digit_boxes)
        return analysis

    accepted_digits: list[str] = []
    candidates: list[dict[str, object]] = []
    for dx, dy, dw, dh in digit_boxes:
        digit_crop = binary[dy:dy + dh, dx:dx + dw]
        digit, confidence = _match_digit(digit_crop, templates)
        accepted = digit >= 0 and confidence >= THRESHOLD_DIGIT_MATCH
        candidate = {
            "box": [int(dx), int(dy), int(dw), int(dh)],
            "digit": int(digit) if digit >= 0 else None,
            "confidence": round(float(confidence), 4),
            "accepted": accepted,
        }
        candidates.append(candidate)
        if accepted:
            accepted_digits.append(str(digit))

    analysis["candidate_count"] = len(candidates)
    analysis["accepted_count"] = sum(1 for candidate in candidates if candidate["accepted"])
    analysis["digits"] = accepted_digits
    analysis["candidates"] = candidates

    if stage_format:
        analysis["text"] = f"{accepted_digits[0]}-{accepted_digits[1]}" if len(accepted_digits) >= 2 else ""
        analysis["value"] = analysis["text"]
    else:
        parsed_value = _digits_to_int(accepted_digits, max_digits=max_digits)
        analysis["text"] = "".join(accepted_digits)
        analysis["value"] = parsed_value

    return analysis


def build_snapshot_diagnostics(
    screenshot_img: np.ndarray,
    snapshot: UISnapshot,
    champion_templates: dict[str, np.ndarray] | None = None,
    item_templates: dict[str, np.ndarray] | None = None,
    frame_origin: tuple[int, int] = (0, 0),
) -> dict[str, object]:
    screenshot_img = _ensure_bgr(screenshot_img)
    champion_templates = champion_templates or {}
    item_templates = item_templates or {}
    shop_visible = _shop_visible(screenshot_img, frame_origin=frame_origin)
    foreground_window = get_foreground_window_title()

    diagnostics: dict[str, object] = {
        "summary": {
            "phase": snapshot.phase.value,
            "in_game": snapshot.in_game,
            "carousel_visible": snapshot.carousel_visible,
            "shop_visible": shop_visible,
            "foreground_window": foreground_window,
            "foreground_matches_tft": is_probable_tft_window(foreground_window),
            "stage": snapshot.stage,
            "timer": snapshot.timer,
            "gold": snapshot.gold,
            "level": snapshot.level,
            "hp": snapshot.hp,
            "board_occupancy": snapshot.board_occupancy,
        },
        "ocr": {
            "gold": _analyze_digit_region(screenshot_img, brd.GOLD_REGION, frame_origin=frame_origin, template_group="default"),
            "level": _analyze_digit_region(screenshot_img, brd.LEVEL_REGION, frame_origin=frame_origin, template_group="small", max_digits=2),
            "stage": _analyze_digit_region(screenshot_img, brd.STAGE_REGION, frame_origin=frame_origin, template_group="small", stage_format=True),
            "timer": _analyze_digit_region(screenshot_img, brd.ROUND_TIMER_REGION, frame_origin=frame_origin, template_group="large", max_digits=2),
            "hp": _analyze_digit_region(screenshot_img, brd.HP_REGION, frame_origin=frame_origin, template_group="small", max_digits=3),
        },
        "items": [],  # No item feature
        "shop": [],
        "board": [],
    }

    if snapshot.in_game and champion_templates:
        for slot_index, (slot_x, slot_y) in enumerate(brd.SHOP_SLOTS):
            crop = _crop_region(screenshot_img, slot_x, slot_y, half_w=70, half_h=50, frame_origin=frame_origin)
            ranked = _rank_name_matches_in_crop(
                crop,
                champion_templates,
                scales=(1.0, 0.8, 0.6),
            )[:3]
            best_score = ranked[0][1] if ranked else 0.0
            diagnostics["shop"].append(
                {
                    "slot": int(slot_index),
                    "name": snapshot.shop[slot_index],
                    "cost": int(snapshot.shop_costs[slot_index]) if slot_index < len(snapshot.shop_costs) else 0,
                    "confidence": round(float(best_score), 4),
                    "quality": _confidence_band(float(best_score)),
                    "top_candidates": [[name, score] for name, score in ranked],
                }
            )

    for unit in snapshot.board_units:
        diagnostics["board"].append(
            {
                "row": int(unit.row),
                "col": int(unit.col),
                "name": unit.name,
                "star_level": int(unit.star_level),
                "confidence": round(float(unit.confidence), 4),
                "quality": _confidence_band(float(unit.confidence)),
            }
        )

    return diagnostics


def describe_snapshot_diagnostics(report: dict[str, object]) -> str:
    summary = report["summary"]
    foreground_window = summary.get("foreground_window") or "?"
    lines = [
        (
            f"phase={summary['phase']} in_game={summary['in_game']} carousel={summary['carousel_visible']} "
            f"shop_visible={summary['shop_visible']} "
            f"window={foreground_window!r} tft_window={summary['foreground_matches_tft']} "
            f"stage={summary['stage'] or '?'} timer={summary['timer']} gold={summary['gold']} "
            f"level={summary['level']} hp={summary['hp']} board={summary['board_occupancy']}"
        ),
        "OCR:",
    ]

    for label in ("gold", "level", "stage", "timer", "hp"):
        entry = report["ocr"][label]
        value = entry["value"] if entry["value"] not in (-1, "") else "?"
        digits = "".join(entry["digits"]) if entry["digits"] else "none"
        stats = entry["stats"]
        lines.append(
            f"  {label}: value={value} digits={digits} accepted={entry['accepted_count']}/{entry['candidate_count']} "
            f"brightness={stats['brightness']} sat={stats['saturation']} var={stats['variance']}"
        )

    item_entries = report["items"]
    if item_entries:
        lines.append("Items:")
        for entry in item_entries:
            if not entry["occupied"] and not entry["name"]:
                continue
            top_candidates = ", ".join(f"{name}:{score:.2f}" for name, score in entry["top_candidates"]) or "none"
            lines.append(
                f"  slot {entry['slot']}: occupied={entry['occupied']} guess={entry['name'] or '?'} "
                f"score={entry['confidence']:.2f} quality={entry['quality']} top=[{top_candidates}]"
            )

    shop_entries = report["shop"]
    if shop_entries:
        lines.append("Shop:")
        for entry in shop_entries:
            top_candidates = ", ".join(f"{name}:{score:.2f}" for name, score in entry["top_candidates"]) or "none"
            lines.append(
                f"  slot {entry['slot']}: {entry['name'] or '?'} cost={entry['cost'] or '?'} "
                f"score={entry['confidence']:.2f} quality={entry['quality']} top=[{top_candidates}]"
            )
    elif not summary["in_game"]:
        lines.append("Shop: skipped (not in game)")

    board_entries = report["board"]
    if board_entries:
        lines.append(f"Board units: {len(board_entries)}")
        for entry in board_entries[:8]:
            lines.append(
                f"  occupied ({entry['row']},{entry['col']}): "
                f"{entry['star_level']}* score={entry['confidence']:.2f} quality={entry['quality']}"
            )

    return "\n".join(lines)


def save_snapshot_diagnostic_json(report: dict[str, object], label: str = "snapshot") -> str:
    os.makedirs(DEBUG_DIR, exist_ok=True)
    timestamp = time.strftime("%Y%m%d_%H%M%S")
    filepath = os.path.join(DEBUG_DIR, f"diagnostic_{timestamp}_{label}.json")
    with open(filepath, "w", encoding="utf-8") as handle:
        json.dump(report, handle, indent=2, ensure_ascii=False)
    return filepath


def save_snapshot_diagnostic_frame(
    screenshot_img: np.ndarray,
    snapshot: UISnapshot,
    label: str = "snapshot",
    frame_origin: tuple[int, int] = (0, 0),
) -> str:
    """Save a diagnostic frame annotated with OCR regions and detected state."""
    os.makedirs(DEBUG_DIR, exist_ok=True)
    frame = _ensure_bgr(screenshot_img.copy())

    for slot_index, (slot_x, slot_y) in enumerate(brd.SHOP_SLOTS):
        slot_x, slot_y = _to_local_point((slot_x, slot_y), frame_origin)
        x1, y1 = slot_x - 70, slot_y - 50
        x2, y2 = slot_x + 70, slot_y + 50
        cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 0, 255), 2)
        if slot_index < len(snapshot.shop) and snapshot.shop[slot_index]:
            item_label = snapshot.shop[slot_index]
            if slot_index < len(snapshot.shop_costs) and snapshot.shop_costs[slot_index] > 0:
                item_label += f" {snapshot.shop_costs[slot_index]}g"
            cv2.putText(frame, item_label, (x1, y1 - 6), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 1)

    for slot_index, (bench_x, bench_y) in enumerate(brd.BENCH_SLOTS):
        bench_x, bench_y = _to_local_point((bench_x, bench_y), frame_origin)
        cv2.circle(frame, (bench_x, bench_y), 8, (0, 255, 255), 2)
        if slot_index < len(snapshot.bench) and snapshot.bench[slot_index]:
            cv2.putText(frame, snapshot.bench[slot_index], (bench_x - 28, bench_y - 14), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (0, 255, 255), 1)

    # No item feature - skip item bench visualization

    for unit in snapshot.board_units:
        board_x, board_y = brd.get_board_hex_coords(unit.row, unit.col)
        board_x, board_y = _to_local_point((board_x, board_y), frame_origin)
        cv2.circle(frame, (board_x, board_y), 10, (255, 200, 0), 2)
        label_text = f"{unit.name or '?'} {unit.star_level}*"
        cv2.putText(frame, label_text, (board_x - 30, board_y - 12), cv2.FONT_HERSHEY_SIMPLEX, 0.35, (255, 200, 0), 1)

    diagnostic_regions = [
        (brd.GOLD_REGION, f"Gold {snapshot.gold}"),
        (brd.LEVEL_REGION, f"Lv {snapshot.level}"),
        (brd.STAGE_REGION, f"Stage {snapshot.stage or '?'}"),
        (brd.ROUND_TIMER_REGION, f"Timer {snapshot.timer}"),
        (brd.HP_REGION, f"HP {snapshot.hp}"),
        (brd.CAROUSEL_CENTER_REGION, f"Carousel {snapshot.carousel_visible}"),
    ]
    for region, text in diagnostic_regions:
        x, y, width, height = _to_local_region(region, frame_origin)
        cv2.rectangle(frame, (x, y), (x + width, y + height), (255, 255, 0), 2)
        cv2.putText(frame, text, (x, max(16, y - 6)), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 255, 0), 1)

    cv2.putText(frame, f"Phase: {snapshot.phase.value}", (26, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2)
    cv2.putText(frame, f"Round key: {snapshot.round_key or '?'}", (26, 58), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (220, 220, 220), 2)

    timestamp = time.strftime("%Y%m%d_%H%M%S")
    filepath = os.path.join(DEBUG_DIR, f"diagnostic_{timestamp}_{label}.png")
    cv2.imwrite(filepath, frame)
    return filepath


def save_calibration_preview_frame(
    screenshot_img: np.ndarray,
    label: str = "calibration",
    frame_origin: tuple[int, int] = (0, 0),
) -> str:
    """Save a frame showing the currently active calibration anchors and regions."""
    os.makedirs(DEBUG_DIR, exist_ok=True)
    frame = _ensure_bgr(screenshot_img.copy())

    for slot_index, (slot_x, slot_y) in enumerate(brd.SHOP_SLOTS):
        slot_x, slot_y = _to_local_point((slot_x, slot_y), frame_origin)
        cv2.circle(frame, (slot_x, slot_y), 10, (0, 0, 255), 2)
        cv2.putText(frame, f"shop {slot_index}", (slot_x - 26, slot_y - 14), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (0, 0, 255), 1)

    for slot_index, (bench_x, bench_y) in enumerate(brd.BENCH_SLOTS):
        bench_x, bench_y = _to_local_point((bench_x, bench_y), frame_origin)
        cv2.circle(frame, (bench_x, bench_y), 9, (0, 255, 255), 2)
        cv2.putText(frame, f"bench {slot_index}", (bench_x - 26, bench_y - 12), cv2.FONT_HERSHEY_SIMPLEX, 0.35, (0, 255, 255), 1)

    for (row, col), (board_x, board_y) in brd.BOARD_HEXES.items():
        board_x, board_y = _to_local_point((board_x, board_y), frame_origin)
        cv2.circle(frame, (board_x, board_y), 10, (255, 200, 0), 2)
        cv2.putText(frame, f"{row},{col}", (board_x - 12, board_y - 12), cv2.FONT_HERSHEY_SIMPLEX, 0.35, (255, 200, 0), 1)

    preview_regions = [
        (brd.GOLD_REGION, "Gold"),
        (brd.LEVEL_REGION, "Level"),
        (brd.STAGE_REGION, "Stage"),
        (brd.ROUND_TIMER_REGION, "Timer"),
        (brd.HP_REGION, "HP"),
        (brd.CAROUSEL_CENTER_REGION, "Carousel"),
    ]
    for region, region_label in preview_regions:
        x, y, width, height = _to_local_region(region, frame_origin)
        cv2.rectangle(frame, (x, y), (x + width, y + height), (255, 255, 0), 2)
        cv2.putText(frame, region_label, (x, max(18, y - 6)), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (255, 255, 0), 1)

    cv2.putText(frame, "Calibration preview", (26, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2)
    timestamp = time.strftime("%Y%m%d_%H%M%S")
    filepath = os.path.join(DEBUG_DIR, f"calibration_{timestamp}_{label}.png")
    cv2.imwrite(filepath, frame)
    return filepath


def _read_shop_with_template_details(
    screenshot_img: np.ndarray,
    champion_templates: dict[str, np.ndarray],
    threshold: float = THRESHOLD_CHAMPION_MATCH,
    frame_origin: tuple[int, int] = (0, 0),
    scales: tuple[float, ...] = (1.0, 0.9),
    signature: str = "",
) -> list[ShopSlotVision]:
    screenshot_img = _ensure_bgr(screenshot_img)
    details = _empty_shop_details(signature)
    for slot_idx in range(5):
        slot_x, slot_y = brd.SHOP_SLOTS[slot_idx]
        crop = _crop_region(screenshot_img, slot_x, slot_y, half_w=70, half_h=50, frame_origin=frame_origin)
        ranked_scores = _rank_name_matches_in_crop(crop, champion_templates, scales=scales)
        if not ranked_scores:
            continue

        best_name, best_score = ranked_scores[0]
        second_score = ranked_scores[1][1] if len(ranked_scores) > 1 else 0.0
        if best_score < threshold:
            continue

        details[slot_idx] = ShopSlotVision(
            slot=slot_idx,
            name=best_name,
            cost=detect_slot_cost(screenshot_img, slot_idx, frame_origin=frame_origin),
            source="template",
            confidence=float(best_score),
            margin=float(best_score - second_score),
            signature=signature,
        )
    return details


def _fill_shop_detail_costs(
    screenshot_img: np.ndarray,
    details: list[ShopSlotVision],
    frame_origin: tuple[int, int] = (0, 0),
) -> list[ShopSlotVision]:
    for detail in details:
        if detail.source == "target_template":
            continue
        if detail.name and detail.cost <= 0:
            detail.cost = detect_slot_cost(screenshot_img, detail.slot, frame_origin=frame_origin)
    return details


def read_shop_details(
    screenshot_img: np.ndarray,
    champion_templates: dict[str, np.ndarray],
    threshold: float = THRESHOLD_CHAMPION_MATCH,
    frame_origin: tuple[int, int] = (0, 0),
    use_ocr: bool = True,
    ocr_reader=None,
    buy_targets: set[str] | None = None,
    buy_priority: list[str] | tuple[str, ...] | None = None,
    scales: tuple[float, ...] = (1.0, 0.9),
    async_ocr: bool = True,
) -> list[ShopSlotVision]:
    """Read shop slots with source/confidence metadata.

    The buy-target path scans at most FAST_TARGET_TEMPLATE_MAX_COUNT templates
    synchronously, then consumes/schedules OCR in the background.
    """
    started_at = time.perf_counter()
    screenshot_img = _ensure_bgr(screenshot_img)
    signature = compute_shop_signature(screenshot_img, frame_origin=frame_origin)
    details = _empty_shop_details(signature)

    if buy_targets:
        details = _read_shop_with_name_template_details(
            screenshot_img,
            buy_targets,
            buy_priority=buy_priority,
            frame_origin=frame_origin,
            signature=signature,
        )
        fast_templates = _select_fast_target_templates(champion_templates, buy_targets, buy_priority)
        details = _merge_shop_details(
            details,
            _read_shop_with_target_template_details(
                screenshot_img,
                fast_templates,
                frame_origin=frame_origin,
                signature=signature,
            ),
        )

        if use_ocr and ocr_reader is not None and any(not detail.name for detail in details[:5]):
            if async_ocr:
                _consume_completed_shop_ocr_jobs()
                now = time.monotonic()
                cached_full_details = _get_cached_shop_ocr_details(
                    _shop_ocr_key(signature, buy_targets, True),
                    now,
                )
                cached_strip_details = _get_cached_shop_ocr_details(
                    _shop_ocr_key(signature, buy_targets, False),
                    now,
                )
                if cached_full_details is not None:
                    details = _merge_shop_details(details, cached_full_details)
                elif cached_strip_details is not None:
                    details = _merge_shop_details(details, cached_strip_details)
                    if any(not detail.name for detail in details[:5]):
                        _schedule_shop_ocr_scan(
                            screenshot_img,
                            ocr_reader,
                            frame_origin,
                            buy_targets,
                            True,
                            signature,
                        )
                else:
                    # Keep the live loop non-blocking: first submit a fast strip
                    # OCR pass, then let a later tick request slot fallback if
                    # the strip result still leaves target slots empty.
                    _schedule_shop_ocr_scan(
                        screenshot_img,
                        ocr_reader,
                        frame_origin,
                        buy_targets,
                        False,
                        signature,
                    )
            else:
                details = _merge_shop_details(
                    details,
                    _read_shop_with_ocr_details(
                        screenshot_img,
                        ocr_reader,
                        frame_origin=frame_origin,
                        buy_targets=buy_targets,
                        allow_slot_fallback=True,
                        signature=signature,
                    ),
                )
    else:
        if use_ocr and ocr_reader is not None:
            details = _read_shop_with_ocr_details(
                screenshot_img,
                ocr_reader,
                frame_origin=frame_origin,
                buy_targets=buy_targets,
                allow_slot_fallback=True,
                signature=signature,
            )

        template_details = _read_shop_with_template_details(
            screenshot_img,
            champion_templates,
            threshold=threshold,
            frame_origin=frame_origin,
            scales=scales,
            signature=signature,
        )
        details = _merge_shop_details(details, template_details)

    details = _fill_shop_detail_costs(screenshot_img, details, frame_origin=frame_origin)
    names = _shop_detail_names(details)
    _log_read_shop_perf(started_at, names, buy_targets, use_ocr and ocr_reader is not None)
    return details


def read_shop(
    screenshot_img: np.ndarray,
    champion_templates: dict[str, np.ndarray],
    threshold: float = THRESHOLD_CHAMPION_MATCH,
    frame_origin: tuple[int, int] = (0, 0),
    use_ocr: bool = True,
    ocr_reader=None,
    buy_targets: set[str] | None = None,
    buy_priority: list[str] | tuple[str, ...] | None = None,
    scales: tuple[float, ...] = (1.0, 0.9),
    async_ocr: bool = True,
) -> list[str | None]:
    """Read the 5 shop slots and identify which champion is in each slot.

    Args:
        screenshot_img: Full screenshot
        champion_templates: Dict of champion name -> template image
        threshold: Matching threshold for template matching
        frame_origin: (x, y) offset for resolution scaling
        use_ocr: If True, use OCR for detection (fallback to template)
        ocr_reader: EasyOCR reader instance (optional, created if None)
        buy_targets: Set of champion names to buy - if provided, only scan these (FAST!)
        scales: Template scales to try (default: 1.0, 0.9 - reduced for speed)

    Returns:
        List of 5 champion names (or None if not detected)
    """
    details = read_shop_details(
        screenshot_img,
        champion_templates,
        threshold=threshold,
        frame_origin=frame_origin,
        use_ocr=use_ocr,
        ocr_reader=ocr_reader,
        buy_targets=buy_targets,
        buy_priority=buy_priority,
        scales=scales,
        async_ocr=async_ocr,
    )
    return _shop_detail_names(details)


def _read_shop_with_ocr(
    screenshot_img: np.ndarray,
    ocr_reader,
    frame_origin: tuple[int, int] = (0, 0),
    buy_targets: set[str] | None = None,
    allow_slot_fallback: bool = True,
) -> list[str | None]:
    """Read shop champions using OCR (EasyOCR).

    Args:
        screenshot_img: Full screenshot
        ocr_reader: EasyOCR reader instance
        frame_origin: (x, y) offset for resolution scaling
        buy_targets: Set of champion names to buy - if provided, only return matches in this set
    """
    details = _read_shop_with_ocr_details(
        screenshot_img,
        ocr_reader,
        frame_origin=frame_origin,
        buy_targets=buy_targets,
        allow_slot_fallback=allow_slot_fallback,
        signature=compute_shop_signature(screenshot_img, frame_origin=frame_origin),
    )
    return _shop_detail_names(details)


def _read_shop_with_ocr_details(
    screenshot_img: np.ndarray,
    ocr_reader,
    frame_origin: tuple[int, int] = (0, 0),
    buy_targets: set[str] | None = None,
    allow_slot_fallback: bool = True,
    signature: str = "",
) -> list[ShopSlotVision]:
    """Read shop champions using OCR and return rich per-slot metadata."""
    if ocr_reader is None:
        return _empty_shop_details(signature)

    name_regions = get_shop_name_regions()
    results = _empty_shop_details(signature)
    confidences = [0.0] * 5

    strip_crop, strip_regions = _build_shop_name_strip(
        screenshot_img,
        name_regions[:5],
        frame_origin=frame_origin,
    )
    if strip_crop.size != 0:
        for bbox, text, conf in _read_ocr_text_candidates(strip_crop, ocr_reader):
            if conf < OCR_MIN_NAME_CONFIDENCE:
                continue

            center = _bbox_center(bbox)
            if center is None:
                continue

            slot_index = _resolve_shop_name_slot(
                center[0],
                center[1],
                strip_regions,
            )
            if slot_index is None or not (0 <= slot_index < 5):
                continue

            normalized = _resolve_ocr_champion_name(
                text,
                allow_fuzzy=bool(conf >= OCR_FUZZY_MIN_CONFIDENCE),
                allowed_names=buy_targets,
            )
            if normalized is None or conf <= confidences[slot_index]:
                continue

            results[slot_index] = ShopSlotVision(
                slot=slot_index,
                name=normalized,
                cost=detect_slot_cost(screenshot_img, slot_index, frame_origin=frame_origin),
                source="ocr",
                confidence=float(conf),
                margin=0.0,
                signature=signature,
            )
            confidences[slot_index] = float(conf)

        if any(detail.name for detail in results) and not allow_slot_fallback:
            return results

    if not allow_slot_fallback:
        return results

    for slot_index, (slot_x, slot_y) in enumerate(brd.SHOP_SLOTS):
        if results[slot_index].name:
            continue

        candidate_regions: list[tuple[int, int, int, int]] = []
        if slot_index < len(name_regions):
            candidate_regions.append(name_regions[slot_index])

        for fallback_region in (
            (int(slot_x - 72), int(slot_y - 64), 144, 30),
            (int(slot_x - 64), int(slot_y - 52), 128, 28),
            (int(slot_x - 84), int(slot_y - 78), 168, 34),
        ):
            if fallback_region not in candidate_regions:
                candidate_regions.append(fallback_region)

        best_name: str | None = None
        best_confidence = 0.0

        for region_x, region_y, region_w, region_h in candidate_regions:
            name_crop = _crop_absolute_region(
                screenshot_img,
                region_x,
                region_y,
                region_w,
                region_h,
                frame_origin=frame_origin,
            )
            if name_crop.size == 0:
                continue

            ocr_name, ocr_confidence = _ocr_champion_name(
                name_crop,
                ocr_reader,
                allowed_names=buy_targets,
            )
            if ocr_name is not None and ocr_confidence > best_confidence:
                best_name = ocr_name
                best_confidence = ocr_confidence
                if best_confidence >= OCR_STRONG_CONFIDENCE:
                    break

        if best_name is not None:
            results[slot_index] = ShopSlotVision(
                slot=slot_index,
                name=best_name,
                cost=detect_slot_cost(screenshot_img, slot_index, frame_origin=frame_origin),
                source="ocr",
                confidence=float(best_confidence),
                margin=0.0,
                signature=signature,
            )

    return results[:5]


def _load_shop_name_regions() -> list[tuple[int, int, int, int]] | None:
    """Load calibrated shop-name OCR regions from known local paths."""
    module_dir = os.path.dirname(os.path.abspath(__file__))
    candidate_paths = [
        os.path.join(module_dir, "name_coords.py"),
        os.path.join(module_dir, "archives", "setup_validation", "name_coords.py"),
        "name_coords.py",
        os.path.join("archives", "setup_validation", "name_coords.py"),
    ]

    for candidate in candidate_paths:
        if not os.path.exists(candidate):
            continue

        try:
            module_name = f"_shop_name_coords_{abs(hash(candidate))}"
            spec = importlib.util.spec_from_file_location(module_name, candidate)
            if spec is None or spec.loader is None:
                continue
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)

            explicit_regions = getattr(module, "NAME_SLOT_REGIONS", None)
            if isinstance(explicit_regions, (list, tuple)) and len(explicit_regions) >= 5:
                parsed_regions: list[tuple[int, int, int, int]] = []
                for entry in explicit_regions[:5]:
                    if not isinstance(entry, (list, tuple)) or len(entry) != 4:
                        parsed_regions = []
                        break
                    parsed_regions.append(
                        (
                            int(entry[0]),
                            int(entry[1]),
                            int(entry[2]),
                            int(entry[3]),
                        )
                    )
                if len(parsed_regions) == 5:
                    return parsed_regions

            start_x = int(getattr(module, "NAME_START_X"))
            start_y = int(getattr(module, "NAME_START_Y"))
            name_width = int(getattr(module, "NAME_WIDTH"))
            name_height = int(getattr(module, "NAME_HEIGHT"))
            slot_spacing = int(getattr(module, "SLOT_SPACING"))
            return [
                (
                    start_x + (index * slot_spacing),
                    start_y,
                    name_width,
                    name_height,
                )
                for index in range(5)
            ]
        except Exception:
            continue

    return None


def get_shop_name_regions() -> list[tuple[int, int, int, int]]:
    global _shop_name_regions_cache
    loader_key = id(_load_shop_name_regions)
    if _shop_name_regions_cache is None or _shop_name_regions_cache[0] != loader_key:
        calibrated_regions = _load_shop_name_regions()
        _shop_name_regions_cache = (
            loader_key,
            list(calibrated_regions[:5]) if calibrated_regions is not None else None,
        )

    calibrated_regions = _shop_name_regions_cache[1]
    if calibrated_regions is not None:
        return list(calibrated_regions[:5])

    return [
        (int(slot_x - 72), int(slot_y - 64), 144, 30)
        for slot_x, slot_y in brd.SHOP_SLOTS[:5]
    ]


def get_shop_name_probe_region(pad_x: int = 12, pad_y: int = 8) -> tuple[int, int, int, int]:
    regions = get_shop_name_regions()
    left = min(region[0] for region in regions) - pad_x
    top = min(region[1] for region in regions) - pad_y
    right = max(region[0] + region[2] for region in regions) + pad_x
    bottom = max(region[1] + region[3] for region in regions) + pad_y
    return (int(left), int(top), int(right - left), int(bottom - top))


def _prepare_ocr_variants(crop: np.ndarray) -> list[np.ndarray]:
    gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
    _threshold_otsu, binary_otsu = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    variants = [binary_otsu]
    if float(np.mean(binary_otsu == 255)) > 0.52:
        variants.append(cv2.bitwise_not(binary_otsu))
    return variants


def _read_ocr_text_candidates(crop: np.ndarray, reader) -> list[tuple[object, str, float]]:
    if reader is None or crop.size == 0 or not hasattr(reader, "readtext"):
        return []

    candidates: list[tuple[object, str, float]] = []
    for variant in _prepare_ocr_variants(crop):
        ocr_results = reader.readtext(
            variant,
            allowlist="ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz'",
            min_size=5,
            contrast_ths=0.2,
            width_ths=0.5,
        )
        for bbox, text, conf in ocr_results:
            candidates.append((bbox, str(text), float(conf)))
    return candidates


def _bbox_center(bbox: object) -> tuple[float, float] | None:
    if not isinstance(bbox, (list, tuple)) or not bbox:
        return None

    xs: list[float] = []
    ys: list[float] = []
    for point in bbox:
        if not isinstance(point, (list, tuple)) or len(point) < 2:
            continue
        xs.append(float(point[0]))
        ys.append(float(point[1]))

    if not xs or not ys:
        return None
    return (sum(xs) / len(xs), sum(ys) / len(ys))


def _resolve_shop_name_slot(
    center_x: float,
    center_y: float,
    name_regions: list[tuple[int, int, int, int]],
) -> int | None:
    best_idx: int | None = None
    best_distance = float("inf")

    for idx, (region_x, region_y, region_w, region_h) in enumerate(name_regions):
        if region_x <= center_x <= (region_x + region_w) and region_y <= center_y <= (region_y + region_h):
            return idx

        region_center_x = region_x + (region_w / 2.0)
        region_center_y = region_y + (region_h / 2.0)
        distance = abs(center_x - region_center_x) + (abs(center_y - region_center_y) * 1.5)
        if distance < best_distance:
            best_distance = distance
            best_idx = idx

    return best_idx


def _build_shop_name_strip(
    screenshot_img: np.ndarray,
    name_regions: list[tuple[int, int, int, int]],
    frame_origin: tuple[int, int] = (0, 0),
    gap: int = 8,
) -> tuple[np.ndarray, list[tuple[int, int, int, int]]]:
    if not name_regions:
        return np.empty((0, 0, 3), dtype=np.uint8), []

    max_height = max(int(region[3]) for region in name_regions)
    total_width = sum(int(region[2]) for region in name_regions) + (max(0, len(name_regions) - 1) * gap)
    strip = np.zeros((max_height, total_width, 3), dtype=np.uint8)
    strip_regions: list[tuple[int, int, int, int]] = []

    cursor_x = 0
    for region_x, region_y, region_w, region_h in name_regions:
        crop = _crop_absolute_region(
            screenshot_img,
            region_x,
            region_y,
            region_w,
            region_h,
            frame_origin=frame_origin,
        )
        crop_h = min(int(region_h), crop.shape[0])
        crop_w = min(int(region_w), crop.shape[1])
        if crop_h > 0 and crop_w > 0:
            strip[0:crop_h, cursor_x:cursor_x + crop_w] = crop[0:crop_h, 0:crop_w]

        strip_regions.append((cursor_x, 0, int(region_w), max_height))
        cursor_x += int(region_w) + gap

    return strip, strip_regions


def _ocr_champion_name(
    crop: np.ndarray,
    reader,
    allowed_names: set[str] | None = None,
) -> tuple[str | None, float]:
    """OCR a champion name crop and return (name, confidence).

    Args:
        crop: Image crop of the champion name region
        reader: EasyOCR reader instance
        allowed_names: Set of champion names to allow - if provided, only return matches in this set (FAST!)
    """
    if reader is None:
        return None, 0.0

    best_name: str | None = None
    best_confidence = 0.0
    raw_ocr_texts: list[str] = []

    for _bbox, text, conf in _read_ocr_text_candidates(crop, reader):
        raw_ocr_texts.append(f"{text}({conf:.2f})")
        if conf < OCR_MIN_NAME_CONFIDENCE:
            continue
        normalized = _resolve_ocr_champion_name(
            text,
            allow_fuzzy=bool(conf >= OCR_FUZZY_MIN_CONFIDENCE),
            allowed_names=allowed_names,
        )
        if normalized is None:
            logger.debug(f"    OCR raw='{text}' ({conf:.2f}) -> normalized=None (allowed={allowed_names})")
            continue
        if conf > best_confidence:
            best_name = normalized
            best_confidence = float(conf)
            logger.debug(f"    OCR raw='{text}' ({conf:.2f}) -> {normalized}")

    if not raw_ocr_texts:
        logger.debug(f"    OCR: no text found in crop")
    return best_name, best_confidence


def _resolve_ocr_champion_name(
    raw_text: str | None,
    allow_fuzzy: bool = True,
    allowed_names: set[str] | None = None,
) -> str | None:
    """Resolve OCR text to a champion name.

    Args:
        raw_text: Raw OCR text
        allow_fuzzy: Whether to allow fuzzy matching
        allowed_names: Set of champion names to allow - if provided, only return matches in this set (FAST!)
    """
    if not raw_text:
        return None

    normalized = config.normalize_champion_name(raw_text)
    if normalized in config.CHAMPION_COSTS:
        # If allowed_names provided, check if this is in the allowed set
        if allowed_names is not None and normalized not in allowed_names:
            return None  # Not a buy target, skip it
        return normalized

    compact = re.sub(r"[^A-Za-z0-9]", "", str(raw_text)).lower()
    if len(compact) < 3:
        return None

    if not allow_fuzzy:
        return None

    if allowed_names is not None:
        allowed_lower = _get_allowed_name_lookup(allowed_names)
        close_matches = difflib.get_close_matches(compact, list(allowed_lower.keys()), n=1, cutoff=0.86)
        if not close_matches:
            return None
        return allowed_lower.get(close_matches[0])

    close_matches = difflib.get_close_matches(compact, list(_champion_name_lookup_lower.keys()), n=1, cutoff=0.86)
    if not close_matches:
        return None
    return _champion_name_lookup_lower.get(close_matches[0])


def _crop_absolute_region(
    image: np.ndarray,
    x: int,
    y: int,
    width: int,
    height: int,
    frame_origin: tuple[int, int] = (0, 0),
) -> np.ndarray:
    image_h, image_w = image.shape[:2]
    local_x, local_y = _to_local_point((x, y), frame_origin)
    x1 = max(0, int(local_x))
    y1 = max(0, int(local_y))
    x2 = min(image_w, int(local_x + width))
    y2 = min(image_h, int(local_y + height))
    if x2 <= x1 or y2 <= y1:
        return np.empty((0, 0, 3), dtype=np.uint8)
    return image[y1:y2, x1:x2]


def detect_slot_cost(
    screenshot_img: np.ndarray,
    slot_idx: int,
    frame_origin: tuple[int, int] = (0, 0),
) -> int:
    """
    Detect the cost tier of a shop slot based on border color.
    Returns cost (1-5) or 0 if unknown.
    """
    screenshot_img = _ensure_bgr(screenshot_img)
    slot_x, slot_y = brd.SHOP_SLOTS[slot_idx]
    slot_x, slot_y = _to_local_point((slot_x, slot_y), frame_origin)

    border_y = max(0, slot_y - 48)
    sample_region = screenshot_img[border_y:border_y + 5, max(0, slot_x - 20):slot_x + 20]
    if sample_region.size == 0:
        return 0

    avg_color = np.mean(sample_region, axis=(0, 1))
    best_cost = 0
    best_dist = 999.0

    for cost, color in COST_COLORS_BGR.items():
        dist = np.sqrt(sum((avg_color[i] - color[i]) ** 2 for i in range(3)))
        if dist < best_dist:
            best_dist = dist
            best_cost = cost

    return best_cost if best_dist < 80 else 0


def _detect_shop_costs(
    screenshot_img: np.ndarray,
    slot_indices: list[int],
    frame_origin: tuple[int, int] = (0, 0),
) -> list[int]:
    shop_costs = [0] * 5
    for slot_idx in slot_indices:
        if 0 <= slot_idx < 5:
            shop_costs[slot_idx] = detect_slot_cost(screenshot_img, slot_idx, frame_origin=frame_origin)
    return shop_costs


def _populate_shop_fields(
    snapshot: UISnapshot,
    screenshot_img: np.ndarray,
    champion_templates: dict[str, np.ndarray],
    frame_origin: tuple[int, int] = (0, 0),
    ocr_reader=None,
    shop_ocr_only: bool = False,
    buy_targets: set[str] | None = None,
    buy_priority: list[str] | tuple[str, ...] | None = None,
    async_ocr: bool = True,
) -> None:
    snapshot.shop_signature = compute_shop_signature(screenshot_img, frame_origin=frame_origin)
    # ── BUY-TARGET PATH ──────────────────────────────────────────────────────────
    # Restrict OCR/template matching to buy-target names so shop detection stays
    # accurate without scanning the full champion pool.
    if buy_targets:
        details = read_shop_details(
            screenshot_img,
            champion_templates,
            frame_origin=frame_origin,
            ocr_reader=ocr_reader,
            use_ocr=ocr_reader is not None,
            buy_targets=buy_targets,
            buy_priority=buy_priority,
            async_ocr=async_ocr,
        )
        snapshot.shop_details = details
        snapshot.shop_signature = details[0].signature if details else snapshot.shop_signature
        snapshot.shop = _shop_detail_names(details)
        snapshot.shop_costs = [detail.cost if detail.name else 0 for detail in details[:5]]
        return
    # ── STANDARD PATH ────────────────────────────────────────────────────────────
    shop_templates = {} if shop_ocr_only else champion_templates
    details = read_shop_details(
        screenshot_img,
        shop_templates,
        frame_origin=frame_origin,
        ocr_reader=ocr_reader,
        use_ocr=True,
        buy_targets=buy_targets,
        async_ocr=async_ocr,
    )
    if shop_ocr_only and not any(detail.name for detail in details) and champion_templates:
        details = read_shop_details(
            screenshot_img,
            champion_templates,
            frame_origin=frame_origin,
            ocr_reader=ocr_reader,
            use_ocr=False,
            buy_targets=buy_targets,
            async_ocr=async_ocr,
        )

    snapshot.shop_details = details
    snapshot.shop_signature = details[0].signature if details else snapshot.shop_signature
    snapshot.shop = _shop_detail_names(details)
    snapshot.shop_costs = [detail.cost if detail.name else 0 for detail in details[:5]]


def save_debug_frame(
    screenshot_img: np.ndarray,
    shop_results: list,
    label: str = "",
    frame_origin: tuple[int, int] = (0, 0),
) -> str:
    """Save a debug frame with timestamp for later analysis."""
    os.makedirs(DEBUG_DIR, exist_ok=True)

    timestamp = time.strftime("%Y%m%d_%H%M%S")
    filename = f"debug_{timestamp}_{label}.png"
    filepath = os.path.join(DEBUG_DIR, filename)

    frame = _ensure_bgr(screenshot_img.copy())

    for i in range(min(5, len(shop_results))):
        slot_x, slot_y = brd.SHOP_SLOTS[i]
        slot_x, slot_y = _to_local_point((slot_x, slot_y), frame_origin)
        x1, y1 = slot_x - 70, slot_y - 50
        x2, y2 = slot_x + 70, slot_y + 50
        cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 0, 255), 2)
        name = shop_results[i] if shop_results[i] else "?"
        cv2.putText(
            frame,
            name,
            (x1, y1 - 5),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.5,
            (0, 255, 0),
            1,
        )

    cv2.imwrite(filepath, frame)
    return filepath


def read_gold(screenshot_img: np.ndarray, frame_origin: tuple[int, int] = (0, 0)) -> int:
    """Read the player's current gold from the screen."""
    digits = _read_digit_sequence_from_region(screenshot_img, brd.GOLD_REGION, frame_origin=frame_origin, template_group="default")
    return _digits_to_int(digits)


def read_level(screenshot_img: np.ndarray, frame_origin: tuple[int, int] = (0, 0)) -> int:
    """Read the player's current level from the bottom-left UI."""
    digits = _read_digit_sequence_from_region(screenshot_img, brd.LEVEL_REGION, frame_origin=frame_origin, template_group="small")
    return _digits_to_int(digits, max_digits=2)


def read_hp(screenshot_img: np.ndarray, frame_origin: tuple[int, int] = (0, 0)) -> int:
    """Read the player's current HP from the right-side UI."""
    digits = _read_digit_sequence_from_region(screenshot_img, brd.HP_REGION, frame_origin=frame_origin, template_group="small")
    return _digits_to_int(digits)


def read_stage(screenshot_img: np.ndarray, frame_origin: tuple[int, int] = (0, 0)) -> str:
    """Read the stage display near the top center. Returns a string like '3-2'."""
    digits = _read_digit_sequence_from_region(screenshot_img, brd.STAGE_REGION, frame_origin=frame_origin, template_group="small")
    if len(digits) >= 2:
        return f"{digits[0]}-{digits[1]}"
    return ""


def read_round_timer(screenshot_img: np.ndarray, frame_origin: tuple[int, int] = (0, 0)) -> int:
    """Read the round countdown timer near the top center."""
    digits = _read_digit_sequence_from_region(screenshot_img, brd.ROUND_TIMER_REGION, frame_origin=frame_origin, template_group="large")
    return _digits_to_int(digits, max_digits=2)


def read_bench(
    screenshot_img: np.ndarray,
    champion_templates: dict[str, np.ndarray],
    threshold: float = THRESHOLD_CHAMPION_MATCH,
    frame_origin: tuple[int, int] = (0, 0),
) -> list[str | None]:
    """Scan bench slots and identify champions sitting on the bench."""
    screenshot_img = _ensure_bgr(screenshot_img)
    results = [None] * 9

    for slot_idx in range(9):
        bx, by = brd.BENCH_SLOTS[slot_idx]
        crop = _crop_region(screenshot_img, bx, by, half_w=50, half_h=50, frame_origin=frame_origin)
        name, _confidence = _match_name_in_crop(
            crop,
            champion_templates,
            scales=(0.5, 0.6, 0.8),
            threshold=threshold,
        )
        results[slot_idx] = name

    return results


def detect_board_state(
    screenshot_img: np.ndarray,
    champion_templates: dict[str, np.ndarray],
    threshold: float = THRESHOLD_CHAMPION_MATCH,
    frame_origin: tuple[int, int] = (0, 0),
) -> list[BoardUnitVision]:
    """Detect occupied board hexes and rough star levels."""
    screenshot_img = _ensure_bgr(screenshot_img)
    board_units: list[BoardUnitVision] = []

    for (row, col), (x, y) in brd.BOARD_HEXES.items():
        crop = _crop_region(
            screenshot_img,
            x,
            y,
            half_w=brd.BOARD_SCAN_RADIUS,
            half_h=brd.BOARD_SCAN_RADIUS,
            frame_origin=frame_origin,
        )
        if crop.size == 0:
            continue
        if not _region_is_occupied(crop, min_variance=BOARD_MIN_VARIANCE, min_saturation=BOARD_MIN_SATURATION, min_brightness=BOARD_MIN_BRIGHTNESS):
            continue

        board_units.append(
            BoardUnitVision(
                row=row,
                col=col,
                name=None,
                star_level=_estimate_star_level(crop),
                confidence=0.65,
            )
        )

    return board_units


def detect_carousel(screenshot_img: np.ndarray, frame_origin: tuple[int, int] = (0, 0)) -> bool:
    """Best-effort carousel detector using the bright shared center platform."""
    screenshot_img = _ensure_bgr(screenshot_img)
    x, y, w, h = _to_local_region(brd.CAROUSEL_CENTER_REGION, frame_origin)
    crop = screenshot_img[y:y + h, x:x + w]
    if crop.size == 0:
        return False

    hsv = cv2.cvtColor(crop, cv2.COLOR_BGR2HSV)
    saturation = float(np.mean(hsv[:, :, 1]))
    brightness = float(np.mean(hsv[:, :, 2]))
    gold_mask = cv2.inRange(hsv, (15, 80, 120), (40, 255, 255))
    gold_ratio = float(np.count_nonzero(gold_mask)) / gold_mask.size
    return brightness > CAROUSEL_MIN_BRIGHTNESS and saturation > CAROUSEL_MIN_SATURATION and gold_ratio > CAROUSEL_MIN_GOLD_RATIO


def detect_phase(
    screenshot_img: np.ndarray,
    stage: str = "",
    timer: int = -1,
    gold: int = -1,
    level: int = -1,
    shop_visible: bool | None = None,
    window_matches_tft: bool | None = None,
    frame_origin: tuple[int, int] = (0, 0),
) -> tuple[GamePhase, bool]:
    """Detect the current game phase from the UI."""
    screenshot_img = _ensure_bgr(screenshot_img)
    if window_matches_tft is None:
        window_matches_tft = is_probable_tft_window(get_foreground_window_title())

    strong_signal = bool(stage) or timer >= 0 or gold >= 0 or level > 0
    if not window_matches_tft and not strong_signal:
        return GamePhase.IDLE, False

    if shop_visible is None:
        shop_visible = _shop_visible(screenshot_img, frame_origin=frame_origin)

    if detect_carousel(screenshot_img, frame_origin=frame_origin) and window_matches_tft and strong_signal and not shop_visible:
        return GamePhase.CAROUSEL, True

    in_game = strong_signal or shop_visible
    if not in_game:
        return GamePhase.IDLE, False

    if timer >= 15:
        return GamePhase.PLANNING, False
    if 0 <= timer < 15:
        return GamePhase.COMBAT, False

    return (GamePhase.PLANNING if shop_visible else GamePhase.COMBAT), False


def capture_core_snapshot(
    screenshot_img: np.ndarray,
    previous_snapshot: UISnapshot | None = None,
    frame_origin: tuple[int, int] = (0, 0),
) -> UISnapshot:
    """Capture the lightest possible snapshot used for phase polling.

    Args:
        screenshot_img: Full screenshot
        previous_snapshot: Previous snapshot for continuity
        frame_origin: (x, y) offset for resolution scaling
    """
    screenshot_img = _ensure_bgr(screenshot_img)
    timestamp = time.time()

    stage = ""
    timer = -1
    gold = -1
    level = -1
    hp = -1

    shop_visible = _shop_visible(screenshot_img, frame_origin=frame_origin)
    window_matches_tft = is_probable_tft_window(get_foreground_window_title())
    recently_in_game = (
        previous_snapshot is not None
        and previous_snapshot.in_game
        and (timestamp - previous_snapshot.screen_timestamp) <= 45.0
    )
    can_reuse_phase_ocr = (
        previous_snapshot is not None
        and previous_snapshot.in_game
        and previous_snapshot.is_planning()
        and shop_visible
        and previous_snapshot.screen_timestamp > 0
        and (timestamp - previous_snapshot.screen_timestamp) <= PHASE_OCR_REUSE_SECONDS
    )
    if can_reuse_phase_ocr:
        stage = previous_snapshot.stage
        timer = previous_snapshot.timer
    elif window_matches_tft or shop_visible or recently_in_game:
        try:
            stage = read_stage(screenshot_img, frame_origin=frame_origin)
            timer = read_round_timer(screenshot_img, frame_origin=frame_origin)
        except Exception as exc:
            logger.debug("Phase OCR failed: %s", exc)

    phase, carousel_visible = detect_phase(
        screenshot_img,
        stage=stage,
        timer=timer,
        gold=gold,
        level=level,
        shop_visible=shop_visible,
        window_matches_tft=window_matches_tft,
        frame_origin=frame_origin,
    )
    round_key = _build_round_key(stage, timer, previous_snapshot, phase=phase, screen_timestamp=timestamp)
    strong_signal = shop_visible or bool(stage) or timer >= 0
    in_game = strong_signal or carousel_visible or recently_in_game

    return UISnapshot(
        phase=phase,
        in_game=in_game,
        carousel_visible=carousel_visible,
        stage=stage,
        round_key=round_key,
        timer=timer,
        gold=gold,
        level=level,
        hp=hp,
        screen_timestamp=timestamp,
    )


def _can_reuse_previous_shop_phase(
    previous_snapshot: UISnapshot | None,
    timestamp: float,
    max_age: float = SHOP_PHASE_REUSE_SECONDS,
) -> bool:
    if previous_snapshot is None:
        return False
    if not previous_snapshot.in_game or not previous_snapshot.is_planning():
        return False
    if previous_snapshot.screen_timestamp <= 0:
        return False
    return max(0.0, timestamp - previous_snapshot.screen_timestamp) <= max_age


def _shop_snapshot_from_previous_phase(previous_snapshot: UISnapshot, timestamp: float) -> UISnapshot:
    return UISnapshot(
        phase=previous_snapshot.phase,
        in_game=previous_snapshot.in_game,
        carousel_visible=previous_snapshot.carousel_visible,
        stage=previous_snapshot.stage,
        round_key=previous_snapshot.round_key,
        timer=previous_snapshot.timer,
        gold=previous_snapshot.gold,
        level=previous_snapshot.level,
        hp=previous_snapshot.hp,
        shop_signature=previous_snapshot.shop_signature,
        shop=list(previous_snapshot.shop),
        shop_costs=list(previous_snapshot.shop_costs),
        shop_details=list(previous_snapshot.shop_details),
        bench=list(previous_snapshot.bench),
        board_units=list(previous_snapshot.board_units),
        board_occupancy=int(previous_snapshot.board_occupancy),
        screen_timestamp=timestamp,
    )


def capture_shop_snapshot(
    screenshot_img: np.ndarray,
    champion_templates: dict[str, np.ndarray],
    previous_snapshot: UISnapshot | None = None,
    frame_origin: tuple[int, int] = (0, 0),
    ocr_reader=None,
    shop_ocr_only: bool = False,
    buy_targets: set[str] | None = None,
    buy_priority: list[str] | tuple[str, ...] | None = None,
    include_gold: bool = True,
    trust_previous_phase: bool = True,
    async_ocr: bool = True,
) -> UISnapshot:
    """Capture a lightweight shop-focused snapshot for buy/reroll loops."""
    timestamp = time.time()
    if trust_previous_phase and _can_reuse_previous_shop_phase(previous_snapshot, timestamp):
        snapshot = _shop_snapshot_from_previous_phase(previous_snapshot, timestamp)
    else:
        snapshot = capture_core_snapshot(screenshot_img, previous_snapshot=previous_snapshot, frame_origin=frame_origin)
    if not snapshot.in_game or snapshot.phase == GamePhase.CAROUSEL:
        return snapshot

    if include_gold:
        snapshot.gold = read_gold(screenshot_img, frame_origin=frame_origin)

    _populate_shop_fields(
        snapshot,
        screenshot_img,
        champion_templates,
        frame_origin=frame_origin,
        ocr_reader=ocr_reader,
        shop_ocr_only=shop_ocr_only,
        buy_targets=buy_targets,
        buy_priority=buy_priority,
        async_ocr=async_ocr,
    )
    if snapshot.phase == GamePhase.PLANNING and any(snapshot.shop):
        snapshot.phase = GamePhase.SHOPPING
    return snapshot


def capture_ui_snapshot(
    screenshot_img: np.ndarray,
    champion_templates: dict[str, np.ndarray],
    item_templates: dict[str, np.ndarray] | None = None,
    previous_snapshot: UISnapshot | None = None,
    frame_origin: tuple[int, int] = (0, 0),
    ocr_reader=None,
    shop_ocr_only: bool = False,
    include_bench: bool = True,
    include_board: bool = True,
    buy_targets: set[str] | None = None,
    buy_priority: list[str] | tuple[str, ...] | None = None,
    async_ocr: bool = True,
) -> UISnapshot:
    """Capture a full game snapshot for strategy and execution.

    Args:
        screenshot_img: Full screenshot
        champion_templates: Dict of champion templates
        item_templates: Dict of item templates (unused in core mode)
        previous_snapshot: Previous snapshot for continuity
        frame_origin: (x, y) offset for resolution scaling
        ocr_reader: EasyOCR reader instance for OCR-based detection
        buy_targets: Set of champion names to buy for faster scanning
    """
    snapshot = capture_core_snapshot(screenshot_img, previous_snapshot=previous_snapshot, frame_origin=frame_origin)
    if not snapshot.in_game:
        return snapshot

    if snapshot.phase != GamePhase.CAROUSEL:
        _populate_shop_fields(
            snapshot,
            screenshot_img,
            champion_templates,
            frame_origin=frame_origin,
            ocr_reader=ocr_reader,
            shop_ocr_only=shop_ocr_only,
            buy_targets=buy_targets,
            buy_priority=buy_priority,
            async_ocr=async_ocr,
        )

        if include_bench:
            snapshot.bench = read_bench(screenshot_img, champion_templates, frame_origin=frame_origin)
        elif previous_snapshot is not None:
            snapshot.bench = list(previous_snapshot.bench)

        if include_board:
            snapshot.board_units = detect_board_state(screenshot_img, champion_templates, frame_origin=frame_origin)
            snapshot.board_occupancy = len(snapshot.board_units)
        elif previous_snapshot is not None:
            snapshot.board_units = list(previous_snapshot.board_units)
            snapshot.board_occupancy = int(previous_snapshot.board_occupancy)

        # No item feature

        if snapshot.phase == GamePhase.PLANNING and any(snapshot.shop):
            snapshot.phase = GamePhase.SHOPPING
        elif snapshot.phase == GamePhase.PLANNING and snapshot.board_units:
            snapshot.phase = GamePhase.POSITIONING

    return snapshot


def _crop_region(
    image: np.ndarray,
    center_x: int,
    center_y: int,
    half_w: int,
    half_h: int,
    frame_origin: tuple[int, int] = (0, 0),
) -> np.ndarray:
    center_x, center_y = _to_local_point((center_x, center_y), frame_origin)
    x1 = max(0, center_x - half_w)
    y1 = max(0, center_y - half_h)
    x2 = min(image.shape[1], center_x + half_w)
    y2 = min(image.shape[0], center_y + half_h)
    return image[y1:y2, x1:x2]


def _load_digit_templates(template_group: str = "default") -> dict[int, np.ndarray]:
    if template_group in _digit_template_cache:
        return _digit_template_cache[template_group]

    if template_group == "large":
        digits_dir = os.path.join("assets", "digits", "large")
    elif template_group == "small":
        digits_dir = os.path.join("assets", "digits", "small")
    else:
        digits_dir = os.path.join("assets", "digits")

    templates: dict[int, np.ndarray] = {}
    if not os.path.exists(digits_dir):
        _digit_template_cache[template_group] = templates
        return templates

    for digit in range(10):
        filepath = os.path.join(digits_dir, f"{digit}.png")
        if not os.path.exists(filepath):
            continue
        img = cv2.imread(filepath, cv2.IMREAD_GRAYSCALE)
        if img is None:
            continue
        _threshold, binary = cv2.threshold(img, 128, 255, cv2.THRESH_BINARY)
        if np.mean(binary == 255) > 0.55:
            binary = cv2.bitwise_not(binary)
        templates[digit] = binary

    _digit_template_cache[template_group] = templates
    return templates


def _read_digit_sequence_from_region(
    screenshot_img: np.ndarray,
    region: tuple[int, int, int, int],
    frame_origin: tuple[int, int] = (0, 0),
    template_group: str = "default",
) -> list[str]:
    image = _ensure_bgr(screenshot_img)
    x, y, w, h = _to_local_region(region, frame_origin)
    crop = image[y:y + h, x:x + w]
    if crop.size == 0:
        return []

    gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
    gray = cv2.resize(gray, None, fx=2.0, fy=2.0, interpolation=cv2.INTER_CUBIC)
    gray = cv2.GaussianBlur(gray, (3, 3), 0)
    _threshold, binary = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    if np.mean(binary == 255) > 0.5:
        binary = cv2.bitwise_not(binary)

    contours, _hierarchy = cv2.findContours(binary, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        return []

    height = binary.shape[0]
    digit_boxes = []
    for contour in contours:
        dx, dy, dw, dh = cv2.boundingRect(contour)
        if dh < max(8, int(height * 0.28)) or dw < 3:
            continue
        digit_boxes.append((dx, dy, dw, dh))

    digit_boxes.sort(key=lambda box: box[0])
    templates = _load_digit_templates(template_group)
    if not templates:
        return []

    digits: list[str] = []
    for dx, dy, dw, dh in digit_boxes:
        digit_crop = binary[dy:dy + dh, dx:dx + dw]
        digit, confidence = _match_digit(digit_crop, templates)
        if digit >= 0 and confidence >= THRESHOLD_DIGIT_MATCH:
            digits.append(str(digit))

    return digits


def _match_digit(digit_crop: np.ndarray, templates: dict[int, np.ndarray]) -> tuple[int, float]:
    best_digit = -1
    best_value = 0.0

    for digit, template in templates.items():
        resized_template = cv2.resize(
            template,
            (digit_crop.shape[1], digit_crop.shape[0]),
            interpolation=cv2.INTER_NEAREST,
        )
        for candidate in (digit_crop, cv2.bitwise_not(digit_crop)):
            result = cv2.matchTemplate(
                candidate.astype(np.uint8),
                resized_template.astype(np.uint8),
                cv2.TM_CCOEFF_NORMED,
            )
            _min_val, max_val, _min_loc, _max_loc = cv2.minMaxLoc(result)
            if max_val > best_value:
                best_value = max_val
                best_digit = digit

    return best_digit, float(best_value)


def _digits_to_int(digits: list[str], max_digits: int | None = None) -> int:
    if not digits:
        return -1
    try:
        if max_digits is None:
            return int("".join(digits))
        return int("".join(digits[:max_digits]))
    except ValueError:
        return -1


def _match_name_in_crop(
    crop: np.ndarray,
    templates: dict[str, np.ndarray],
    scales: tuple[float, ...],
    threshold: float,
    method: str = "default",
) -> tuple[str | None, float]:
    ranked_scores = _rank_name_matches_in_crop(crop, templates, scales=scales, method=method)
    if not ranked_scores:
        return None, 0.0

    best_name, best_value = ranked_scores[0]
    if best_value < threshold:
        return None, float(best_value)
    return best_name, float(best_value)


def _region_is_occupied(
    crop: np.ndarray,
    min_variance: float,
    min_saturation: float,
    min_brightness: float,
) -> bool:
    if crop.size == 0:
        return False

    gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
    hsv = cv2.cvtColor(crop, cv2.COLOR_BGR2HSV)
    variance = float(np.var(gray))
    saturation = float(np.mean(hsv[:, :, 1]))
    brightness = float(np.mean(hsv[:, :, 2]))

    if brightness < min_brightness:
        return False
    if variance >= min_variance:
        return True
    return saturation >= min_saturation and variance >= min_variance * 0.6


def _estimate_star_level(crop: np.ndarray) -> int:
    hsv = cv2.cvtColor(crop, cv2.COLOR_BGR2HSV)
    border = np.concatenate(
        [
            hsv[:8, :, :].reshape(-1, 3),
            hsv[-8:, :, :].reshape(-1, 3),
            hsv[:, :8, :].reshape(-1, 3),
            hsv[:, -8:, :].reshape(-1, 3),
        ],
        axis=0,
    )
    gold_ratio = np.mean(
        (border[:, 0] >= 15)
        & (border[:, 0] <= 40)
        & (border[:, 1] >= 70)
        & (border[:, 2] >= 130)
    )
    silver_ratio = np.mean((border[:, 1] <= 40) & (border[:, 2] >= 150))

    if gold_ratio > 0.20:
        return 3
    if gold_ratio > 0.10 or silver_ratio > 0.16:
        return 2
    return 1


def _build_round_key(
    stage: str,
    timer: int,
    previous_snapshot: UISnapshot | None,
    phase: GamePhase = GamePhase.IDLE,
    screen_timestamp: float = 0.0,
) -> str:
    planning_phases = {GamePhase.PLANNING, GamePhase.SHOPPING, GamePhase.POSITIONING}
    if stage:
        if (
            previous_snapshot is not None
            and phase in planning_phases
            and previous_snapshot.is_planning()
            and previous_snapshot.round_key
        ):
            return previous_snapshot.round_key
        return stage

    if previous_snapshot is not None:
        if phase in planning_phases:
            if previous_snapshot.is_planning() and previous_snapshot.round_key:
                return previous_snapshot.round_key
            if previous_snapshot.round_key and previous_snapshot.phase in {GamePhase.COMBAT, GamePhase.CAROUSEL}:
                base_round_key = previous_snapshot.round_key.split(":next", 1)[0]
                return f"{base_round_key}:next"
            if screen_timestamp > 0:
                return f"planning:{int(screen_timestamp)}"
        if previous_snapshot.round_key:
            return previous_snapshot.round_key

    if phase in planning_phases and screen_timestamp > 0:
        return f"planning:{int(screen_timestamp)}"
    if previous_snapshot is not None:
        return previous_snapshot.round_key
    return ""


def _shop_visible(screenshot_img: np.ndarray, frame_origin: tuple[int, int] = (0, 0)) -> bool:
    screenshot_img = _ensure_bgr(screenshot_img)
    region = get_shop_region()
    local_region = _to_local_region(
        (region["left"], region["top"], region["width"], region["height"]),
        frame_origin,
    )
    crop = screenshot_img[
        local_region[1]:local_region[1] + local_region[3],
        local_region[0]:local_region[0] + local_region[2],
    ]
    if crop.size == 0:
        return False
    return float(np.mean(cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY))) > 22.0
