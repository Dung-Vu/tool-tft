"""
TFT Bot — V5 calibration tool.

Captures all important shop, bench, board, item, and OCR regions into
calibration.json so board.py can override its defaults automatically.

Usage:
    python calibrate.py
"""

from __future__ import annotations

import ctypes
import json
import os


# Make process DPI-aware so GetCursorPos / GetSystemMetrics return
# physical pixels (1920x1080) not logical pixels (1536x864 at 125% DPI).
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass

CALIBRATION_FILE = "calibration.json"


class POINT(ctypes.Structure):
    _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]


def _get_cursor_pos() -> tuple[int, int]:
    point = POINT()
    ctypes.windll.user32.GetCursorPos(ctypes.byref(point))
    return (point.x, point.y)


def _wait_for_point(prompt: str, allow_skip: bool = False) -> tuple[int, int] | None:
    suffix = " (nhap s roi ENTER de bo qua)" if allow_skip else ""
    response = input(f"    -> {prompt}{suffix} roi nhan ENTER...").strip().lower()
    if allow_skip and response in {"s", "skip"}:
        print("    Skip")
        return None
    position = _get_cursor_pos()
    print(f"    OK: {position}")
    return position


def _wait_for_region(label: str, allow_skip: bool = False) -> tuple[int, int, int, int] | None:
    print(f"\n  [{label}] Chon 2 goc cua vung")
    top_left = _wait_for_point("dua chuot vao goc TRAI-TREN", allow_skip=allow_skip)
    if top_left is None:
        return None

    bottom_right = _wait_for_point("dua chuot vao goc PHAI-DUOI", allow_skip=allow_skip)
    if bottom_right is None:
        return None

    x1 = min(top_left[0], bottom_right[0])
    y1 = min(top_left[1], bottom_right[1])
    x2 = max(top_left[0], bottom_right[0])
    y2 = max(top_left[1], bottom_right[1])
    region = (x1, y1, x2 - x1, y2 - y1)
    print(f"    Region: {region}")
    return region


def _interpolate_slots(start: tuple[int, int], end: tuple[int, int], count: int) -> list[list[int]]:
    slots = []
    for index in range(count):
        x = int(round(start[0] + (end[0] - start[0]) * index / (count - 1)))
        y = int(round(start[1] + (end[1] - start[1]) * index / (count - 1)))
        slots.append([x, y])
    return slots


def main() -> None:
    print("=" * 60)
    print("TFT Bot V5 - Calibration Tool")
    print("=" * 60)
    print()
    print("Tool nay se luu calibration cho phase detection, board, bench va item bench.")
    print("Mo TFT o 1920x1080 borderless, vao practice tool va mo shop truoc khi bat dau.")
    print("HP Region la optional. Neu thay HUD mau khong on dinh, ban co the skip.")
    print()
    input("San sang? Nhan ENTER de bat dau...")

    calibration: dict[str, object] = {}

    print("\n--- SHOP SLOTS (5 slots) ---")
    shop_slots = []
    for slot_index in range(5):
        point = _wait_for_point(f"dua chuot vao GIUA shop slot {slot_index + 1}")
        shop_slots.append([point[0], point[1]])
    calibration["shop_slots"] = shop_slots

    print("\n--- BENCH SLOTS (9 slots) ---")
    bench_start = _wait_for_point("dua chuot vao GIUA bench slot dau tien")
    bench_end = _wait_for_point("dua chuot vao GIUA bench slot cuoi cung")
    calibration["bench_slots"] = _interpolate_slots(bench_start, bench_end, 9)

    print("\n--- ITEM BENCH SLOTS (10 slots) ---")
    item_start = _wait_for_point("dua chuot vao GIUA item slot dau tien")
    item_end = _wait_for_point("dua chuot vao GIUA item slot cuoi cung")
    calibration["item_bench_slots"] = _interpolate_slots(item_start, item_end, 10)

    print("\n--- BOARD HEXES ---")
    board_top_left = _wait_for_point("dua chuot vao GIUA board hex (0,0)")
    board_bottom_right = _wait_for_point("dua chuot vao GIUA board hex (3,6)")
    calibration["board_top_left"] = [board_top_left[0], board_top_left[1]]
    calibration["board_bottom_right"] = [board_bottom_right[0], board_bottom_right[1]]

    # Row 3 is offset by half a hex, so the x-span from (0,0) to (3,6)
    # covers 6.5 hex widths rather than 6.
    hex_width = (board_bottom_right[0] - board_top_left[0]) / 6.5
    hex_height = (board_bottom_right[1] - board_top_left[1]) / 3
    calibration["hex_width"] = round(hex_width, 2)
    calibration["hex_height"] = round(hex_height, 2)
    calibration["board_scan_radius"] = int(round(min(hex_width, hex_height) * 0.45))

    print("\n--- OCR / UI REGIONS ---")
    calibration["gold_region"] = list(_wait_for_region("Gold Region"))
    calibration["level_region"] = list(_wait_for_region("Level Region"))
    calibration["stage_region"] = list(_wait_for_region("Stage Region"))
    calibration["round_timer_region"] = list(_wait_for_region("Round Timer Region"))
    hp_region = _wait_for_region("HP Region (optional)", allow_skip=True)
    if hp_region is not None:
        calibration["hp_region"] = list(hp_region)
    calibration["carousel_center_region"] = list(_wait_for_region("Carousel Center Region"))

    screen_width = ctypes.windll.user32.GetSystemMetrics(0)
    screen_height = ctypes.windll.user32.GetSystemMetrics(1)
    calibration["resolution"] = [screen_width, screen_height]

    with open(CALIBRATION_FILE, "w", encoding="utf-8") as handle:
        json.dump(calibration, handle, indent=2, ensure_ascii=False)

    print()
    print("=" * 60)
    print(f"Luu thanh cong: {os.path.abspath(CALIBRATION_FILE)}")
    print("=" * 60)
    print(json.dumps(calibration, indent=2, ensure_ascii=False))
    print()
    print("Restart bot sau khi calibrate de board.py nap ROI moi.")


if __name__ == "__main__":
    main()
