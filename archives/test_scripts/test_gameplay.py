"""
TFT Bot V5 - Test Core Gameplay (Mua/Roll/Position)

Test nhanh 3 chức năng chính:
1. Tự động mua tướng đúng comp
2. Roll shop (tiêu vàng)
3. Sắp xếp đội hình trên bàn

Usage:
    python test_gameplay.py --comp comps/kaisa_fast8.json
"""
from __future__ import annotations

import argparse
import logging
import time
from pathlib import Path

import cv2
import numpy as np
from mss import mss

import board as brd
import config
import input_handler as inp
import vision_core
from game_state import GameStateMachine
from analytics import AnalyticsLogger
from data_fusion import DataFusionEngine

logging.basicConfig(
    level=logging.INFO,
    format="  %(message)s",
)
logger = logging.getLogger(__name__)


def capture_snapshot(sct, champion_templates, item_templates, ocr_reader=None):
    """Capture full UI snapshot."""
    screenshot = np.array(sct.grab(sct.monitors[1]))
    frame_origin = (0, 0)
    
    snapshot = vision_core.capture_ui_snapshot(
        screenshot,
        champion_templates,
        item_templates=item_templates,
        ocr_reader=ocr_reader,
        frame_origin=frame_origin,
    )
    return screenshot, snapshot


def test_buy_champions(snapshot, champion_templates, comp, current_gold=50):
    """Test mua tướng từ shop."""
    print("\n" + "=" * 60)
    print("TEST 1: MUA TƯỚNG TỪ SHOP")
    print("=" * 60)
    
    shop = snapshot.shop
    shop_costs = snapshot.shop_costs
    
    if not any(shop):
        print("  ⚠ Không phát hiện tướng trong shop")
        print("  → Check OCR hoặc template matching")
        return
    
    # Display shop
    print("\n  Shop hiện tại:")
    for i, (name, cost) in enumerate(zip(shop, shop_costs)):
        name_str = name if name else "???"
        cost_str = str(cost) if cost > 0 else "?"
        in_comp = "✓" if name and config.should_buy(name, comp) else "✗"
        print(f"    Slot {i}: {name_str} ({cost_str}g) [in comp: {in_comp}]")
    
    # Buy priority
    buy_priority = config.get_buy_priority(comp)
    print(f"\n  Buy priority: {buy_priority[:3]}... (top 3)")
    
    # Simulate buying
    print("\n  Action (dry-run):")
    for slot_idx, champ_name in enumerate(shop):
        if not champ_name:
            continue
        if not config.should_buy(champ_name, comp):
            print(f"    - Bỏ qua {champ_name} (không trong comp)")
            continue
        
        cost = shop_costs[slot_idx] if shop_costs[slot_idx] > 0 else config.get_champion_cost(champ_name)
        if cost <= 0:
            print(f"    - Bỏ qua {champ_name} (không rõ cost)")
            continue
        
        if cost > current_gold:
            print(f"    - Bỏ qua {champ_name} (không đủ vàng: {cost} > {current_gold})")
            continue
        
        print(f"    → MUA {champ_name} ({cost}g) từ slot {slot_idx}")
        # Uncomment để mua thật:
        # slot_coords = brd.get_shop_slot_center(slot_idx)
        # inp.click(slot_coords[0], slot_coords[1])
        # current_gold -= cost


def test_roll_shop(snapshot, current_gold=50, max_rolls=5):
    """Test roll shop (tiêu vàng để refresh)."""
    print("\n" + "=" * 60)
    print("TEST 2: ROLL SHOP")
    print("=" * 60)
    
    print(f"\n  Vàng hiện tại: {current_gold}g")
    print(f"  Số roll tối đa: {max_rolls}")
    print(f"  Cost per roll: 2g")
    
    affordable_rolls = min(max_rolls, current_gold // 2)
    print(f"\n  Có thể roll {affordable_rolls} lần")
    
    if affordable_rolls == 0:
        print("  ⚠ Không đủ vàng để roll!")
        return
    
    print("\n  Action (dry-run):")
    for i in range(affordable_rolls):
        print(f"    Roll #{i+1}: -2g (còn {current_gold - 2*(i+1)}g)")
        # Uncomment để roll thật:
        # inp.refresh_shop()
        # time.sleep(0.45)


def test_positioning(snapshot, comp):
    """Test sắp xếp đội hình."""
    print("\n" + "=" * 60)
    print("TEST 3: SẮP XẾP ĐỘI HÌNH")
    print("=" * 60)
    
    # Get current board state
    board_units = snapshot.board_units
    print(f"\n  Tướng trên bàn: {len(board_units)}")
    for unit in board_units:
        pos = f"({unit.row}, {unit.col})"
        stars = "★" * unit.star_level
        print(f"    - {unit.name or 'Unknown'} {pos} {stars}")
    
    # Get comp positioning
    target_positions = comp.get("positions", {})
    if target_positions:
        print(f"\n  Target positions (từ comp):")
        for champ, pos in list(target_positions.items())[:5]:  # Top 5
            print(f"    - {champ}: {pos}")
    
    # Bench
    bench = snapshot.bench
    bench_count = sum(1 for b in bench if b)
    print(f"\n  Bench: {bench_count} tướng")
    for i, champ in enumerate(bench):
        if champ:
            print(f"    Slot {i}: {champ}")
    
    print("\n  Action (dry-run):")
    print("    - Nếu đang trong planning phase:")
    print("      + Di chuyển carry vào vị trí tốt nhất")
    print("      + Xếp tank front-line")
    print("      + Xếp support back-line")
    # Uncomment để position thật:
    # for champ, target_pos in target_positions.items():
    #     if champ in bench:
    #         bench_idx = bench.index(champ)
    #         from_coords = brd.get_bench_slot_center(bench_idx)
    #         to_coords = brd.get_board_hex_coords(target_pos[0], target_pos[1])
    #         inp.drag(from_coords[0], from_coords[1], to_coords[0], to_coords[1])


def main():
    parser = argparse.ArgumentParser(description="TFT Core Gameplay Test")
    parser.add_argument("--comp", default="comps/kaisa_fast8.json", help="Comp JSON")
    parser.add_argument("--gold", type=int, default=50, help="Starting gold for simulation")
    parser.add_argument("--dry-run", action="store_true", default=True, help="Dry run (no clicks)")
    args = parser.parse_args()
    
    print("=" * 60)
    print(" TFT Bot V5 - Core Gameplay Test")
    print("=" * 60)
    
    # Load comp
    try:
        comp = config.load_comp(args.comp)
        print(f"\n✓ Comp: {comp['name']}")
        print(f"  Champions: {len(comp['champions'])} units")
        print(f"  Carry: {comp.get('carry', 'N/A')}")
    except Exception as e:
        print(f"✗ Load comp failed: {e}")
        return
    
    # Load templates
    print("\n  Loading templates...")
    allowed_names = set(comp.get("champions", []))
    champion_templates = vision_core.load_champion_templates("assets/champions", allowed_names=allowed_names)
    item_templates = vision_core.load_item_templates("assets/items/components")
    print(f"  ✓ Champion templates: {len(champion_templates)}/{len(allowed_names)}")
    print(f"  ✓ Item templates: {len(item_templates)}")
    
    # Load OCR
    ocr_reader = None
    try:
        import easyocr
        print("  Loading EasyOCR...")
        ocr_reader = easyocr.Reader(['en'], gpu=False, verbose=False)
        print("  ✓ EasyOCR loaded")
    except ImportError:
        print("  ⚠ EasyOCR not available (template matching only)")
    
    # Wait for user
    print("\n" + "=" * 60)
    print(" ĐANG CHỤP MÀN HÌNH...")
    print("=" * 60)
    print("\n  Đảm bảo TFT đang chạy ở 1920x1080 Borderless")
    print("  Nhấn CTRL+C để hủy")
    time.sleep(2)
    
    # Capture
    with mss() as sct:
        try:
            screenshot, snapshot = capture_snapshot(sct, champion_templates, item_templates, ocr_reader)
        except KeyboardInterrupt:
            print("\n  Hủy bởi user")
            return
    
    # Display snapshot info
    print("\n" + "=" * 60)
    print(" SNAPSHOT INFO")
    print("=" * 60)
    print(f"  Phase: {snapshot.phase.value}")
    print(f"  In game: {snapshot.in_game}")
    print(f"  Stage: {snapshot.stage or '???'}")
    print(f"  Gold: {snapshot.gold if snapshot.gold >= 0 else '???'}")
    print(f"  Level: {snapshot.level if snapshot.level >= 0 else '???'}")
    print(f"  HP: {snapshot.hp if snapshot.hp >= 0 else '???'}")
    
    if not snapshot.in_game:
        print("\n  ⚠ KHÔNG PHẢI TRONG GAME!")
        print("  → Đảm bảo đang trong match TFT")
        return
    
    # Run tests
    test_buy_champions(snapshot, champion_templates, comp, current_gold=args.gold)
    test_roll_shop(snapshot, current_gold=args.gold)
    test_positioning(snapshot, comp)
    
    # Summary
    print("\n" + "=" * 60)
    print(" TEST COMPLETE")
    print("=" * 60)
    print("\n  Để chạy bot đầy đủ:")
    print(f"    python main.py --comp {args.comp}")
    print("\n  Hotkeys:")
    print("    F1    - Toggle AUTO MODE")
    print("    F2    - Debug overlay")
    print("    SPACE - Manual round")
    print("    ESC   - Stop bot")


if __name__ == "__main__":
    main()
