"""
Recalibrate shop slots based on screenshot analysis

From debug image shop_slots_debug_*.png:
- Shop panel visible at bottom of screen
- Champion names (Poppy, Aatrox, etc.) at bottom of each card
- Need to find correct Y position for slot centers
"""
import json
import cv2
import numpy as np
from pathlib import Path

# Load calibration
with open("calibration.json") as f:
    cal = json.load(f)

print("Current calibration:")
print(f"  shop_slots: {cal['shop_slots']}")

# Based on screenshot analysis:
# - Current shop_slots Y: 988-999 (too high, points to traits)
# - Champion names are ~50-60px BELOW current position
# - Slot center should be ~25-30px BELOW current position

# Adjusted shop slots (move DOWN by ~40px to center on cards)
# X positions look OK, just need to adjust Y
old_slots = cal['shop_slots']
new_slots = [
    [old_slots[0][0], old_slots[0][1] + 40],  # Slot 0: x=574, y=1039
    [old_slots[1][0], old_slots[1][1] + 40],  # Slot 1: x=775, y=1028
    [old_slots[2][0], old_slots[2][1] + 40],  # Slot 2: x=984, y=1032
    [old_slots[3][0], old_slots[3][1] + 40],  # Slot 3: x=1176, y=1031
    [old_slots[4][0], old_slots[4][1] + 40],  # Slot 4: x=1386, y=1034
]

print("\nNew calibration:")
print(f"  shop_slots: {new_slots}")

# Update calibration
cal['shop_slots'] = new_slots

# Also update bench slots (same Y adjustment)
old_bench = cal.get('bench_slots', [])
if old_bench:
    new_bench = [[x, y + 40] for x, y in old_bench]
    cal['bench_slots'] = new_bench
    print(f"  bench_slots: {new_bench}")

# Save
with open("calibration.json", "w") as f:
    json.dump(cal, f, indent=2)

print("\nSaved calibration.json")
print("\nNext: Run test_name_detection.py again")
