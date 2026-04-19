"""
TFT Bot Vision Package

Modular vision system for TFT bot:
- window: Window detection utilities  
- regions: UI region definitions
- ocr: Digit and text recognition
- shop: Shop scanning
- board: Board state detection
- items: Item bench detection
- phase: Game phase detection

For backward compatibility, all exports from the original vision module
are re-exported here. Submodules can be imported directly if needed.
"""

from __future__ import annotations

# Re-export from original vision.py for backward compatibility
# This allows `from vision import X` to continue working
from vision_core import (
    COST_COLORS_BGR,
    THRESHOLD_CHAMPION_MATCH,
    THRESHOLD_ITEM_MATCH,
    THRESHOLD_DIGIT_MATCH,
    THRESHOLD_ACCEPT_BUTTON,
    MIN_REGION_VARIANCE,
    MIN_REGION_SATURATION,
    MIN_REGION_BRIGHTNESS,
    BOARD_MIN_VARIANCE,
    BOARD_MIN_SATURATION,
    BOARD_MIN_BRIGHTNESS,
    CAROUSEL_MIN_BRIGHTNESS,
    CAROUSEL_MIN_SATURATION,
    CAROUSEL_MIN_GOLD_RATIO,
    DEBUG_DIR,
    find_template,
    find_all_templates,
    load_champion_templates,
    load_item_templates,
    get_missing_item_template_names,
    describe_snapshot,
    read_gold,
    read_level,
    read_hp,
    read_stage,
    read_round_timer,
    read_bench,
    detect_item_bench,
    detect_board_state,
    detect_carousel,
    detect_phase,
    capture_core_snapshot,
    capture_ui_snapshot,
    build_snapshot_diagnostics,
    describe_snapshot_diagnostics,
    save_snapshot_diagnostic_json,
    save_snapshot_diagnostic_frame,
    save_calibration_preview_frame,
    save_debug_frame,
    read_shop,
    detect_slot_cost,
    get_foreground_window_title,
    get_foreground_window_rect,
    is_probable_tft_window,
    _to_local_point,
    _to_local_region,
    _ensure_bgr,
    _prepare_template_image,
    _normalized_gray,
    _edge_image,
    _region_stats,
    _confidence_band,
    _rank_name_matches_in_crop,
    _analyze_digit_region,
    _crop_region,
    _load_digit_templates,
    _read_digit_sequence_from_region,
    _match_digit,
    _digits_to_int,
    _match_name_in_crop,
    _region_is_occupied,
    _estimate_star_level,
    _build_round_key,
    _shop_visible,
    THRESHOLD_ACCEPT_BUTTON as ACCEPT_BUTTON_THRESHOLD,
)

# Import submodules for direct access (e.g., from vision.window import ...)
from vision import window as _window_module
from vision import regions as _regions_module

# Create aliases in the vision namespace
window = _window_module
regions = _regions_module

__all__ = [
    # Constants
    "COST_COLORS_BGR",
    "THRESHOLD_CHAMPION_MATCH",
    "THRESHOLD_ITEM_MATCH",
    "THRESHOLD_DIGIT_MATCH",
    "THRESHOLD_ACCEPT_BUTTON",
    "MIN_REGION_VARIANCE",
    "MIN_REGION_SATURATION",
    "MIN_REGION_BRIGHTNESS",
    "BOARD_MIN_VARIANCE",
    "BOARD_MIN_SATURATION",
    "BOARD_MIN_BRIGHTNESS",
    "CAROUSEL_MIN_BRIGHTNESS",
    "CAROUSEL_MIN_SATURATION",
    "CAROUSEL_MIN_GOLD_RATIO",
    "DEBUG_DIR",
    # Template functions
    "find_template",
    "find_all_templates",
    "load_champion_templates",
    "load_item_templates",
    "get_missing_item_template_names",
    # OCR
    "read_gold",
    "read_level",
    "read_hp",
    "read_stage",
    "read_round_timer",
    "read_bench",
    # Detection
    "detect_item_bench",
    "detect_board_state",
    "detect_carousel",
    "detect_phase",
    # Capture
    "capture_core_snapshot",
    "capture_ui_snapshot",
    # Diagnostics
    "describe_snapshot",
    "build_snapshot_diagnostics",
    "describe_snapshot_diagnostics",
    "save_snapshot_diagnostic_json",
    "save_snapshot_diagnostic_frame",
    "save_calibration_preview_frame",
    "save_debug_frame",
    "read_shop",
    "detect_slot_cost",
    # Window
    "get_foreground_window_title",
    "get_foreground_window_rect",
    "is_probable_tft_window",
    # Submodules
    "window",
    "regions",
]