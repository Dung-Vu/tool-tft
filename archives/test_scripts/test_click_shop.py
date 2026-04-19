"""
Test click functionality on shop slots.

This script will move to each shop slot and click, one by one, with delays.
Use this to verify click mechanics work correctly.

Usage:
    python test_click_shop.py
"""
import time
import input_handler as inp
import board as brd

print("=" * 60)
print("TFT Shop Click Test")
print("=" * 60)

print("\nShop slot coordinates:")
for i in range(5):
    coords = brd.get_shop_slot_center(i)
    print(f"  Slot {i}: {coords}")

print("\n" + "=" * 60)
print("Will click each shop slot in 3 seconds...")
print("=" * 60)

for i in range(3, 0, -1):
    print(f"  {i}...")
    time.sleep(1)

print("\nStarting clicks...")
print("Make sure you're in game with shop open (5 champions visible)")

# Click each shop slot
for slot_idx in range(5):
    coords = brd.get_shop_slot_center(slot_idx)
    print(f"\nClicking slot {slot_idx} at {coords}...")
    
    # Use input_handler's click function
    inp.click(coords[0], coords[1])
    
    print(f"  -> Clicked! Waiting 0.5s...")
    time.sleep(0.5)

print("\n" + "=" * 60)
print("Done! Check if all 5 slots were clicked correctly.")
print("=" * 60)
