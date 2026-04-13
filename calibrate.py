"""
TFT Bot — Screen Calibration Tool

Run this ONCE to calibrate all pixel coordinates for your screen.
The tool will guide you to click on specific screen positions,
then saves the coordinates to calibration.json.

Usage:
    python calibrate.py
"""

import json
import time
import keyboard
import numpy as np
from mss import mss
import pyautogui

CALIBRATION_FILE = "calibration.json"


def wait_for_click() -> tuple[int, int]:
    """Wait for user to press ENTER, then capture current mouse position."""
    input("    → Di chuột tới vị trí rồi nhấn ENTER...")
    pos = pyautogui.position()
    print(f"    ✅ Ghi nhận: ({pos.x}, {pos.y})")
    return (pos.x, pos.y)


def main():
    print("=" * 60)
    print("TFT Bot — Calibration Tool")
    print("=" * 60)
    print()
    print("Tool nay giup ban dua chuot vao tung vi tri trong game")
    print("roi nhan ENTER de ghi lai toa do pixel chinh xac.")
    print()
    print("!! Mo game TFT o che do Borderless Window 1920x1080 !!")
    print("!! Vao 1 tran Practice Tool va mo shop truoc khi bat dau !!")
    print()
    input("San sang? Nhan ENTER de bat dau...")
    print()

    calibration = {}

    # === SHOP SLOTS ===
    print("--- SHOP SLOTS (5 slots) ---")
    shop_slots = []
    for i in range(5):
        print(f"\n  [Shop Slot {i}] — Di chuot vao GIUA icon tuong slot thu {i+1}")
        pos = wait_for_click()
        shop_slots.append(list(pos))
    calibration["shop_slots"] = shop_slots

    # === BENCH SLOTS ===
    print("\n--- BENCH SLOTS (9 slots) ---")
    print("  Chi can 2 diem: Bench slot dau va slot cuoi")
    print("\n  [Bench Slot 0] — Di chuot vao GIUA bench slot DAU TIEN (ben trai)")
    bench_start = wait_for_click()
    print("\n  [Bench Slot 8] — Di chuot vao GIUA bench slot CUOI CUNG (ben phai)")
    bench_end = wait_for_click()

    bench_slots = []
    for i in range(9):
        x = int(bench_start[0] + (bench_end[0] - bench_start[0]) * i / 8)
        y = int(bench_start[1] + (bench_end[1] - bench_start[1]) * i / 8)
        bench_slots.append([x, y])
    calibration["bench_slots"] = bench_slots

    # === BOARD HEXES ===
    print("\n--- BOARD HEXES ---")
    print("  Chi can 2 goc: Hex (0,0) va Hex (3,6)")
    print("\n  [Board (0,0)] — Hex TRAI-TREN (goc trai, hang sau cung)")
    board_tl = wait_for_click()
    print("\n  [Board (3,6)] — Hex PHAI-DUOI (goc phai, hang truoc nhat)")
    board_br = wait_for_click()

    calibration["board_top_left"] = list(board_tl)
    calibration["board_bottom_right"] = list(board_br)
    calibration["board_rows"] = 4
    calibration["board_cols"] = 7

    # Calculate hex dimensions
    hex_width = (board_br[0] - board_tl[0]) / 6
    hex_height = (board_br[1] - board_tl[1]) / 3
    calibration["hex_width"] = round(hex_width, 1)
    calibration["hex_height"] = round(hex_height, 1)

    # === GOLD REGION ===
    print("\n--- GOLD DISPLAY ---")
    print("\n  [Gold] — Di chuot vao GIUA so vang hien thi")
    gold_pos = wait_for_click()
    calibration["gold_region"] = [gold_pos[0] - 30, gold_pos[1] - 15, 60, 30]

    # === RESOLUTION ===
    calibration["resolution"] = [1920, 1080]

    # === SAVE ===
    with open(CALIBRATION_FILE, "w", encoding="utf-8") as f:
        json.dump(calibration, f, indent=2, ensure_ascii=False)

    print()
    print("=" * 60)
    print(f"Luu thanh cong: {CALIBRATION_FILE}")
    print("=" * 60)
    print()
    print("Noi dung:")
    print(json.dumps(calibration, indent=2))
    print()
    print("Gio ban co the chay: python main.py")


if __name__ == "__main__":
    main()
