"""
TFT Bot — Board Coordinates and UI Regions.

Defaults target 1920x1080 borderless TFT. If calibration.json exists in the
project root, its values override these defaults automatically.

Supports dynamic resolution scaling when calibration.json is not available.
"""

from __future__ import annotations

import json
import logging
import os

import ctypes.wintypes


CALIBRATION_FILE = os.path.join(os.path.dirname(__file__), "calibration.json")
logger = logging.getLogger(__name__)

CORE_CALIBRATION_KEYS = (
    "shop_slots",
    "bench_slots",
    "board_top_left",
    "board_bottom_right",
    "hex_width",
    "hex_height",
    "board_scan_radius",
    "gold_region",
    "level_region",
    "stage_region",
    "round_timer_region",
    "carousel_center_region",
)
OPTIONAL_CALIBRATION_KEYS = (
    "hp_region",
)

BASE_RESOLUTION = (1920, 1080)

DEFAULT_SHOP_SLOTS = [
    (595, 1045),
    (740, 1045),
    (885, 1045),
    (1030, 1045),
    (1175, 1045),
]
DEFAULT_BENCH_SLOTS = [
    (540, 820),
    (645, 820),
    (750, 820),
    (855, 820),
    (960, 820),
    (1065, 820),
    (1170, 820),
    (1275, 820),
    (1380, 820),
]

DEFAULT_BOARD_TOP_LEFT = (420, 450)
DEFAULT_HEX_WIDTH = 105
DEFAULT_HEX_HEIGHT = 95
DEFAULT_BOARD_SCAN_RADIUS = 42

DEFAULT_GOLD_REGION = (870, 976, 60, 30)
DEFAULT_LEVEL_REGION = (360, 976, 30, 25)
DEFAULT_STAGE_REGION = (902, 25, 110, 26)
DEFAULT_ROUND_TIMER_REGION = (862, 20, 190, 54)
DEFAULT_HP_REGION = (1758, 946, 62, 26)
DEFAULT_CAROUSEL_CENTER_REGION = (640, 180, 640, 420)

REFRESH_SHOP_BUTTON = (390, 985)
LOCK_SHOP_BUTTON = (330, 1045)


_current_resolution: tuple[int, int] | None = None
_scale_factor: float = 1.0


def _as_slot_list(raw_value, expected_count: int, fallback: list[tuple[int, int]]) -> list[tuple[int, int]]:
    if not isinstance(raw_value, list) or len(raw_value) != expected_count:
        return fallback

    slots = []
    for point in raw_value:
        if not isinstance(point, (list, tuple)) or len(point) != 2:
            return fallback
        slots.append((int(point[0]), int(point[1])))
    return slots


def _as_region(raw_value, fallback: tuple[int, int, int, int]) -> tuple[int, int, int, int]:
    if not isinstance(raw_value, (list, tuple)) or len(raw_value) != 4:
        return fallback
    region = tuple(int(value) for value in raw_value)
    if region[2] <= 0 or region[3] <= 0:
        return fallback
    return region


def _as_point(raw_value, fallback: tuple[int, int]) -> tuple[int, int]:
    if not isinstance(raw_value, (list, tuple)) or len(raw_value) != 2:
        return fallback
    return (int(raw_value[0]), int(raw_value[1]))


def _as_optional_point(raw_value) -> tuple[int, int] | None:
    if not isinstance(raw_value, (list, tuple)) or len(raw_value) != 2:
        return None
    return (int(raw_value[0]), int(raw_value[1]))


def derive_board_geometry(
    board_top_left: tuple[int, int],
    board_bottom_right: tuple[int, int] | None = None,
    hex_width: float = DEFAULT_HEX_WIDTH,
    hex_height: float = DEFAULT_HEX_HEIGHT,
    scan_radius: float = DEFAULT_BOARD_SCAN_RADIUS,
) -> dict[str, int | tuple[int, int] | None]:
    """
    Resolve effective board geometry.

    Calibration captures the center of board hex (0,0) and (3,6). Because row 3
    is horizontally offset by half a hex, the x-distance spans 6.5 hex widths.
    """
    effective_top_left = (int(board_top_left[0]), int(board_top_left[1]))
    effective_bottom_right = (
        None
        if board_bottom_right is None
        else (int(board_bottom_right[0]), int(board_bottom_right[1]))
    )

    resolved_hex_width = float(hex_width)
    resolved_hex_height = float(hex_height)
    if effective_bottom_right is not None:
        x_delta = effective_bottom_right[0] - effective_top_left[0]
        y_delta = effective_bottom_right[1] - effective_top_left[1]
        if x_delta > 0:
            resolved_hex_width = x_delta / 6.5
        if y_delta > 0:
            resolved_hex_height = y_delta / 3.0

    resolved_scan_radius = float(scan_radius)
    if resolved_scan_radius <= 0:
        resolved_scan_radius = min(resolved_hex_width, resolved_hex_height) * 0.45

    return {
        "board_top_left": effective_top_left,
        "board_bottom_right": effective_bottom_right,
        "hex_width": int(round(resolved_hex_width)),
        "hex_height": int(round(resolved_hex_height)),
        "board_scan_radius": int(round(resolved_scan_radius)),
    }


def _load_calibration() -> dict:
    if not os.path.exists(CALIBRATION_FILE):
        return {}

    try:
        with open(CALIBRATION_FILE, "r", encoding="utf-8") as handle:
            data = json.load(handle)
        if not isinstance(data, dict):
            return {}
        return data
    except (OSError, json.JSONDecodeError) as exc:
        logger.warning("Failed to load calibration.json: %s", exc)
        return {}


CALIBRATION = _load_calibration()

SHOP_SLOTS = _as_slot_list(CALIBRATION.get("shop_slots"), 5, DEFAULT_SHOP_SLOTS)
BENCH_SLOTS = _as_slot_list(CALIBRATION.get("bench_slots"), 9, DEFAULT_BENCH_SLOTS)

_board_geometry = derive_board_geometry(
    board_top_left=_as_point(CALIBRATION.get("board_top_left"), DEFAULT_BOARD_TOP_LEFT),
    board_bottom_right=_as_optional_point(CALIBRATION.get("board_bottom_right")),
    hex_width=float(CALIBRATION.get("hex_width", DEFAULT_HEX_WIDTH)),
    hex_height=float(CALIBRATION.get("hex_height", DEFAULT_HEX_HEIGHT)),
    scan_radius=float(CALIBRATION.get("board_scan_radius", DEFAULT_BOARD_SCAN_RADIUS)),
)
BOARD_TOP_LEFT = _board_geometry["board_top_left"]
BOARD_BOTTOM_RIGHT = _board_geometry["board_bottom_right"]
BOARD_TOP_LEFT_X = int(BOARD_TOP_LEFT[0])
BOARD_TOP_LEFT_Y = int(BOARD_TOP_LEFT[1])
HEX_WIDTH = int(_board_geometry["hex_width"])
HEX_HEIGHT = int(_board_geometry["hex_height"])
BOARD_SCAN_RADIUS = int(_board_geometry["board_scan_radius"])

GOLD_REGION = _as_region(CALIBRATION.get("gold_region"), DEFAULT_GOLD_REGION)
LEVEL_REGION = _as_region(CALIBRATION.get("level_region"), DEFAULT_LEVEL_REGION)
STAGE_REGION = _as_region(CALIBRATION.get("stage_region"), DEFAULT_STAGE_REGION)
ROUND_TIMER_REGION = _as_region(CALIBRATION.get("round_timer_region"), DEFAULT_ROUND_TIMER_REGION)
HP_REGION = _as_region(CALIBRATION.get("hp_region"), DEFAULT_HP_REGION)
CAROUSEL_CENTER_REGION = _as_region(
    CALIBRATION.get("carousel_center_region"),
    DEFAULT_CAROUSEL_CENTER_REGION,
)


def has_calibration() -> bool:
    """Return True when calibration.json overrides are active."""
    return bool(CALIBRATION)


def get_calibration_status() -> dict[str, object]:
    """Return a machine-friendly summary of the active calibration state."""
    file_exists = os.path.exists(CALIBRATION_FILE)
    present_core_keys = sorted(key for key in CORE_CALIBRATION_KEYS if key in CALIBRATION)
    missing_core_keys = sorted(key for key in CORE_CALIBRATION_KEYS if key not in CALIBRATION)
    present_optional_keys = sorted(key for key in OPTIONAL_CALIBRATION_KEYS if key in CALIBRATION)
    missing_optional_keys = sorted(key for key in OPTIONAL_CALIBRATION_KEYS if key not in CALIBRATION)
    resolution = CALIBRATION.get("resolution")
    if not isinstance(resolution, (list, tuple)) or len(resolution) != 2:
        resolution = None

    return {
        "file_path": CALIBRATION_FILE,
        "file_exists": file_exists,
        "active": bool(CALIBRATION),
        "resolution": tuple(int(value) for value in resolution) if resolution else None,
        "board_top_left": BOARD_TOP_LEFT,
        "board_bottom_right": BOARD_BOTTOM_RIGHT,
        "hex_width": HEX_WIDTH,
        "hex_height": HEX_HEIGHT,
        "board_scan_radius": BOARD_SCAN_RADIUS,
        "present_core_keys": present_core_keys,
        "missing_core_keys": missing_core_keys,
        "present_optional_keys": present_optional_keys,
        "missing_optional_keys": missing_optional_keys,
    }


def describe_calibration() -> str:
    """Return a concise text report describing calibration completeness."""
    status = get_calibration_status()
    resolution = status["resolution"]
    resolution_text = f"{resolution[0]}x{resolution[1]}" if resolution else "unknown"
    missing_core_keys = status["missing_core_keys"]
    missing_optional_keys = status["missing_optional_keys"]

    lines = [
        f"file={status['file_path']}",
        f"active={status['active']} file_exists={status['file_exists']} resolution={resolution_text}",
        f"core_keys={len(status['present_core_keys'])}/{len(CORE_CALIBRATION_KEYS)}",
        (
            f"board_top_left={status['board_top_left']} "
            f"board_bottom_right={status['board_bottom_right']} "
            f"hex={status['hex_width']}x{status['hex_height']} "
            f"scan_radius={status['board_scan_radius']}"
        ),
    ]
    if missing_core_keys:
        lines.append(f"core_defaults_for={', '.join(missing_core_keys)}")
    else:
        lines.append("core_defaults_for=none")

    if missing_optional_keys:
        lines.append(f"optional_defaults_for={', '.join(missing_optional_keys)}")
    else:
        lines.append("optional_defaults_for=none")
    return "\n".join(lines)


def get_board_hex_coords(row: int, col: int) -> tuple[int, int]:
    """
    Get pixel coordinates for a board hex position.
    row: 0-3 (0=front/enemy side, 3=back/player side)
    col: 0-6
    """
    if row < 0 or row > 5 or col < 0 or col > 6:
        raise ValueError(f"Invalid hex position: row={row}, col={col}")

    x = BOARD_TOP_LEFT_X + col * HEX_WIDTH
    y = BOARD_TOP_LEFT_Y + row * HEX_HEIGHT

    if row % 2 == 1:
        x += HEX_WIDTH // 2

    return (x, y)


BOARD_HEXES = {}
for row_index in range(6):  # rows 0-5 (0-3 = standard board, 4-5 = extended front)
    for col_index in range(7):
        BOARD_HEXES[(row_index, col_index)] = get_board_hex_coords(row_index, col_index)


def get_shop_slot_center(slot_index: int) -> tuple[int, int]:
    """Get the centre pixel coord of a shop slot (0-4)."""
    if slot_index < 0 or slot_index > 4:
        raise ValueError(f"Invalid shop slot: {slot_index}")
    return SHOP_SLOTS[slot_index]


def get_bench_slot_center(slot_index: int) -> tuple[int, int]:
    """Get the centre pixel coord of a bench slot (0-8)."""
    if slot_index < 0 or slot_index > 8:
        raise ValueError(f"Invalid bench slot: {slot_index}")
    return BENCH_SLOTS[slot_index]


def get_screen_resolution() -> tuple[int, int]:
    """Get the current screen resolution using Windows API.

    Returns:
        Tuple of (width, height) in pixels.
    """
    try:
        user32 = ctypes.windll.user32
        width = user32.GetSystemMetrics(0)  # SM_CXSCREEN
        height = user32.GetSystemMetrics(1)  # SM_CYSCREEN
        return (int(width), int(height))
    except Exception:
        return BASE_RESOLUTION


def get_scale_factor(current_res: tuple[int, int] | None = None) -> float:
    """Calculate the scale factor relative to base resolution.

    Args:
        current_res: Current screen resolution (auto-detected if None)

    Returns:
        Scale factor (1.0 = 1920x1080, 1.5 = 2880x1620, etc.)
    """
    global _current_resolution, _scale_factor

    if current_res is None:
        current_res = get_screen_resolution()

    if current_res == _current_resolution and _scale_factor != 1.0:
        return _scale_factor

    base_w, base_h = BASE_RESOLUTION
    current_w, current_h = current_res

    # Scale factor is the average of width and height ratios
    scale_w = current_w / base_w
    scale_h = current_h / base_h
    scale = (scale_w + scale_h) / 2.0

    _current_resolution = current_res
    _scale_factor = scale

    return scale


def get_uncalibrated_resolution_warning(current_res: tuple[int, int] | None = None) -> str | None:
    """Return a runtime warning when fixed 1920x1080 coordinates may be unsafe."""
    if current_res is None:
        current_res = get_screen_resolution()

    if has_calibration() or tuple(current_res) == BASE_RESOLUTION:
        return None

    return (
        f"Screen is {current_res[0]}x{current_res[1]} with no calibration.json. "
        "Runtime keeps 1920x1080 coordinates; use 1920x1080 borderless or add calibration before live input."
    )


def scale_coordinate(x: int, y: int, scale: float | None = None) -> tuple[int, int]:
    """Scale a coordinate from base resolution to current resolution.

    Args:
        x: X coordinate at base resolution
        y: Y coordinate at base resolution
        scale: Scale factor (computed if None)

    Returns:
        Scaled (x, y) coordinates
    """
    if scale is None:
        scale = get_scale_factor()

    if scale == 1.0:
        return (x, y)

    return (int(x * scale), int(y * scale))


def scale_region(
    region: tuple[int, int, int, int],
    scale: float | None = None,
) -> tuple[int, int, int, int]:
    """Scale a region rectangle from base resolution to current resolution.

    Args:
        region: (x, y, width, height) at base resolution
        scale: Scale factor (computed if None)

    Returns:
        Scaled (x, y, width, height) region
    """
    if scale is None:
        scale = get_scale_factor()

    if scale == 1.0:
        return region

    x, y, w, h = region
    return (int(x * scale), int(y * scale), int(w * scale), int(h * scale))


def get_resolution_config() -> dict[str, tuple[int, int] | float | None]:
    """Get current resolution configuration for diagnostics.

    Returns:
        Dict with resolution info and scale factor.
    """
    current_res = get_screen_resolution()
    scale = get_scale_factor(current_res)

    return {
        "current_resolution": current_res,
        "base_resolution": BASE_RESOLUTION,
        "scale_factor": scale,
        "calibration_active": has_calibration(),
    }


__all__ = [
    "CALIBRATION_FILE",
    "CORE_CALIBRATION_KEYS",
    "OPTIONAL_CALIBRATION_KEYS",
    "BASE_RESOLUTION",
    "DEFAULT_SHOP_SLOTS",
    "DEFAULT_BENCH_SLOTS",
    "DEFAULT_BOARD_TOP_LEFT",
    "DEFAULT_HEX_WIDTH",
    "DEFAULT_HEX_HEIGHT",
    "DEFAULT_BOARD_SCAN_RADIUS",
    "DEFAULT_GOLD_REGION",
    "DEFAULT_LEVEL_REGION",
    "DEFAULT_STAGE_REGION",
    "DEFAULT_ROUND_TIMER_REGION",
    "DEFAULT_HP_REGION",
    "DEFAULT_CAROUSEL_CENTER_REGION",
    "REFRESH_SHOP_BUTTON",
    "LOCK_SHOP_BUTTON",
    "has_calibration",
    "get_calibration_status",
    "describe_calibration",
    "get_board_hex_coords",
    "get_shop_slot_center",
    "get_bench_slot_center",
    "get_screen_resolution",
    "get_scale_factor",
    "get_uncalibrated_resolution_warning",
    "scale_coordinate",
    "scale_region",
    "get_resolution_config",
]
