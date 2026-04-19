"""
Vision V2 - UI Region Detection

Auto-detect UI regions from screenshot (shop, gold, stage, level, etc.).
"""

from __future__ import annotations

from typing import Optional

import cv2
import numpy as np

from vision_v2.models import UIRegions


def detect_ui_regions(screenshot: np.ndarray) -> UIRegions:
    """
    Auto-detect all UI regions from screenshot.
    
    Args:
        screenshot: Full screenshot (BGR)
    
    Returns:
        UIRegions with detected coordinates
    """
    regions = UIRegions()
    
    # Detect shop (bottom center, 5 horizontal slots)
    shop_y, shop_slots = detect_shop_slots(screenshot)
    regions.shop_y = shop_y
    regions.shop_slots = shop_slots
    
    # Detect gold box (green box with number, bottom center)
    gold_box = detect_gold_box(screenshot, shop_y)
    if gold_box:
        regions.gold = gold_box
    
    # Detect stage text (top center)
    stage_box = detect_stage_text(screenshot)
    if stage_box:
        regions.stage = stage_box
    
    # Detect level (next to gold)
    level_box = detect_level_box(screenshot, shop_y)
    if level_box:
        regions.level = level_box
    
    # Detect HP (right side)
    hp_box = detect_hp_box(screenshot)
    if hp_box:
        regions.hp = hp_box
    
    # Detect bench (bottom, above shop)
    bench_slots = detect_bench_slots(screenshot, shop_y)
    regions.bench_slots = bench_slots
    
    # Detect item bench (bottom corners)
    item_bench_slots = detect_item_bench_slots(screenshot, shop_y)
    regions.item_bench_slots = item_bench_slots
    
    return regions


def detect_shop_slots(screenshot: np.ndarray) -> tuple[int, int, list[tuple[int, int, int, int]]]:
    """
    Detect shop slots (5 horizontal slots at bottom).
    
    For 1920x1080: Use hardcoded positions (reliable)
    For other resolutions: Try auto-detect
    
    Args:
        screenshot: Full screenshot
    
    Returns:
        Tuple of (shop_y, shop_slots list)
    """
    height, width = screenshot.shape[:2]
    
    # For 1920x1080 (standard): Use hardcoded positions
    if width == 1920 and height == 1080:
        # Shop slots positions for 1920x1080 (calibrated)
        shop_y = 842
        slot_width = 106
        slot_height = 158
        slot_spacing = 18
        start_x = 525
        
        shop_slots = []
        for i in range(5):
            x = start_x + i * (slot_width + slot_spacing)
            shop_slots.append((x, shop_y, x + slot_width, shop_y + slot_height))
        
        return shop_y, shop_slots
    
    # For other resolutions: Auto-detect (fallback)
    # Shop is typically in bottom 25% of screen
    shop_region = screenshot[int(height * 0.75):, :]
    
    if len(shop_region.shape) == 3:
        gray = cv2.cvtColor(shop_region, cv2.COLOR_BGR2GRAY)
    else:
        gray = shop_region
    
    # Threshold to find bright areas (champion frames)
    _, binary = cv2.threshold(gray, 200, 255, cv2.THRESH_BINARY)
    
    # Find contours
    contours, _ = cv2.findContours(binary, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    
    # Find 5 rectangular contours at similar Y positions
    slot_contours = []
    for contour in contours:
        x, y, w, h = cv2.boundingRect(contour)
        
        # Champion slots are roughly square and similar size
        if 80 <= w <= 150 and 80 <= h <= 150:
            slot_contours.append((x, y + int(height * 0.75), w, h))
    
    # Sort by X position (left to right)
    slot_contours.sort(key=lambda c: c[0])
    
    # Take first 5 (shop has 5 slots)
    shop_slots = []
    for x, y, w, h in slot_contours[:5]:
        shop_slots.append((x, y, x + w, y + h))
    
    # Shop Y is average Y of slots
    if shop_slots:
        shop_y = sum(s[1] for s in shop_slots) // len(shop_slots)
    else:
        # Fallback to hardcoded value (scaled)
        shop_y = int(height * 0.78)
    
    return shop_y, shop_slots


def detect_gold_box(
    screenshot: np.ndarray,
    shop_y: int = 0,
) -> Optional[tuple[int, int, int, int]]:
    """
    Detect gold box (green box with gold amount).
    
    Args:
        screenshot: Full screenshot
        shop_y: Shop Y coordinate
    
    Returns:
        Gold box (x1, y1, x2, y2) or None
    """
    height, width = screenshot.shape[:2]
    
    # Gold box is typically to the right of shop, green color
    # Search area: right side, near shop Y
    
    if shop_y == 0:
        shop_y = int(height * 0.78)
    
    # Define search area
    x_start = int(width * 0.5)
    y_start = int(height * 0.65)
    search_area = screenshot[y_start:shop_y + 100, x_start:]
    
    if len(search_area.shape) == 3:
        # Convert to HSV to detect green color
        hsv = cv2.cvtColor(search_area, cv2.COLOR_BGR2HSV)
        
        # Green color range
        lower_green = np.array([40, 50, 50])
        upper_green = np.array([70, 255, 255])
        mask = cv2.inRange(hsv, lower_green, upper_green)
    else:
        # Grayscale - fallback to brightness
        _, mask = cv2.threshold(search_area, 150, 255, cv2.THRESH_BINARY)
    
    # Find contours
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    
    if contours:
        # Get largest contour (assumed to be gold box)
        largest = max(contours, key=cv2.contourArea)
        x, y, w, h = cv2.boundingRect(largest)
        
        return (
            x + x_start,
            y + y_start,
            x + x_start + w,
            y + y_start + h,
        )
    
    # Fallback to hardcoded position
    return (
        int(width * 0.65),
        int(height * 0.78),
        int(width * 0.75),
        int(height * 0.85),
    )


def detect_stage_text(screenshot: np.ndarray) -> Optional[tuple[int, int, int, int]]:
    """
    Detect stage text region (top center, e.g., "2-1").
    
    Args:
        screenshot: Full screenshot
    
    Returns:
        Stage text box or None
    """
    height, width = screenshot.shape[:2]
    
    # Stage text is at top center
    search_area = screenshot[: int(height * 0.15), int(width * 0.4) : int(width * 0.6)]
    
    if len(search_area.shape) == 3:
        gray = cv2.cvtColor(search_area, cv2.COLOR_BGR2GRAY)
    else:
        gray = search_area
    
    # Threshold to find text (dark on light background)
    _, binary = cv2.threshold(gray, 100, 255, cv2.THRESH_BINARY_INV)
    
    # Find contours
    contours, _ = cv2.findContours(binary, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    
    if contours:
        # Get largest contour (assumed to be stage text)
        largest = max(contours, key=cv2.contourArea)
        x, y, w, h = cv2.boundingRect(largest)
        
        return (
            x + int(width * 0.4),
            y,
            x + int(width * 0.4) + w,
            y + h,
        )
    
    # Fallback
    return (
        int(width * 0.45),
        int(height * 0.05),
        int(width * 0.55),
        int(height * 0.10),
    )


def detect_level_box(
    screenshot: np.ndarray,
    shop_y: int = 0,
) -> Optional[tuple[int, int, int, int]]:
    """
    Detect level box (next to gold).
    
    Args:
        screenshot: Full screenshot
        shop_y: Shop Y coordinate
    
    Returns:
        Level box or None
    """
    height, width = screenshot.shape[:2]
    
    if shop_y == 0:
        shop_y = int(height * 0.78)
    
    # Level is typically to the left of gold box
    # Search area: right side, near shop
    
    gold_box = detect_gold_box(screenshot, shop_y)
    if gold_box:
        # Level is to the left of gold
        return (
            gold_box[0] - 60,
            gold_box[1],
            gold_box[0],
            gold_box[3],
        )
    
    # Fallback
    return (
        int(width * 0.60),
        int(height * 0.78),
        int(width * 0.65),
        int(height * 0.85),
    )


def detect_hp_box(screenshot: np.ndarray) -> Optional[tuple[int, int, int, int]]:
    """
    Detect HP box (right side of screen).
    
    Args:
        screenshot: Full screenshot
    
    Returns:
        HP box or None
    """
    height, width = screenshot.shape[:2]
    
    # HP is typically on right side, middle height
    search_area = screenshot[
        int(height * 0.3) : int(height * 0.7),
        int(width * 0.85) :,
    ]
    
    if len(search_area.shape) == 3:
        # Detect red color (HP bar)
        hsv = cv2.cvtColor(search_area, cv2.COLOR_BGR2HSV)
        lower_red = np.array([0, 50, 50])
        upper_red = np.array([15, 255, 255])
        mask = cv2.inRange(hsv, lower_red, upper_red)
    else:
        _, mask = cv2.threshold(search_area, 100, 255, cv2.THRESH_BINARY)
    
    # Find contours
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    
    if contours:
        largest = max(contours, key=cv2.contourArea)
        x, y, w, h = cv2.boundingRect(largest)
        
        return (
            x + int(width * 0.85),
            y + int(height * 0.3),
            x + int(width * 0.85) + w,
            y + int(height * 0.3) + h,
        )
    
    # Fallback
    return (
        int(width * 0.88),
        int(height * 0.4),
        int(width * 0.98),
        int(height * 0.50),
    )


def detect_bench_slots(
    screenshot: np.ndarray,
    shop_y: int = 0,
) -> list[tuple[int, int, int, int]]:
    """
    Detect bench slots (9 slots above shop).
    
    Args:
        screenshot: Full screenshot
        shop_y: Shop Y coordinate
    
    Returns:
        List of bench slot boxes
    """
    height, width = screenshot.shape[:2]
    
    if shop_y == 0:
        shop_y = int(height * 0.78)
    
    # Bench is above shop, centered
    bench_y = shop_y - 100
    bench_height = 80
    slot_width = 70
    slot_spacing = 10
    
    # Calculate start X to center 9 slots
    total_width = 9 * slot_width + 8 * slot_spacing
    start_x = (width - total_width) // 2
    
    bench_slots = []
    for i in range(9):
        x = start_x + i * (slot_width + slot_spacing)
        bench_slots.append((x, bench_y, x + slot_width, bench_y + bench_height))
    
    return bench_slots


def detect_item_bench_slots(
    screenshot: np.ndarray,
    shop_y: int = 0,
) -> list[tuple[int, int, int, int]]:
    """
    Detect item bench slots (10 slots at bottom corners).
    
    Args:
        screenshot: Full screenshot
        shop_y: Shop Y coordinate
    
    Returns:
        List of item bench slot boxes
    """
    height, width = screenshot.shape[:2]
    
    if shop_y == 0:
        shop_y = int(height * 0.78)
    
    # Item bench is typically at bottom left and right
    item_y = int(height * 0.65)
    slot_size = 50
    
    # 5 slots on left, 5 on right
    item_bench_slots = []
    
    # Left side
    for i in range(5):
        x = 20 + i * (slot_size + 10)
        item_bench_slots.append((x, item_y, x + slot_size, item_y + slot_size))
    
    # Right side
    for i in range(5):
        x = width - 20 - slot_size - i * (slot_size + 10)
        item_bench_slots.append((x, item_y, x + slot_size, item_y + slot_size))
    
    return item_bench_slots


def auto_calibrate_regions(screenshot: np.ndarray) -> UIRegions:
    """
    Auto-calibrate all UI regions.
    
    Args:
        screenshot: Full screenshot
    
    Returns:
        Calibrated UIRegions
    """
    return detect_ui_regions(screenshot)


if __name__ == "__main__":
    # Test region detection
    import sys
    
    if len(sys.argv) > 1:
        # Load test screenshot
        img_path = sys.argv[1]
        screenshot = cv2.imread(img_path)
        
        if screenshot is not None:
            regions = detect_ui_regions(screenshot)
            print(f"Detected regions:")
            print(f"  Shop Y: {regions.shop_y}")
            print(f"  Shop slots: {len(regions.shop_slots)}")
            print(f"  Gold: {regions.gold}")
            print(f"  Stage: {regions.stage}")
            print(f"  Level: {regions.level}")
            print(f"  HP: {regions.hp}")
        else:
            print(f"Failed to load image: {img_path}")
    else:
        print("Usage: python vision_v2/regions.py <screenshot.png>")
