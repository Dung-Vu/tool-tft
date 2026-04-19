"""
Debug shop slot positions
"""
import cv2
import numpy as np
from pathlib import Path
from mss import mss
import board as brd

# Capture
with mss() as sct:
    screenshot = np.array(sct.grab(sct.monitors[1]))

print(f"Screenshot: {screenshot.shape}")
print(f"SHOP_SLOTS: {brd.SHOP_SLOTS}")

# Draw on screenshot
annotated = screenshot.copy()

# Draw SHOP_SLOTS as red X
for i, (sx, sy) in enumerate(brd.SHOP_SLOTS):
    # Draw X at slot center
    size = 30
    cv2.line(annotated, (sx - size, sy - size), (sx + size, sy + size), (0, 0, 255), 3)
    cv2.line(annotated, (sx + size, sy - size), (sx - size, sy + size), (0, 0, 255), 3)
    cv2.putText(annotated, f"#{i}", (sx - 20, sy - 40),
               cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)

# Also draw estimated name region (below slot)
NAME_Y_OFFSET = 65
NAME_HEIGHT = 20
NAME_WIDTH = 80

for i, (sx, sy) in enumerate(brd.SHOP_SLOTS):
    x1 = sx - NAME_WIDTH // 2
    y1 = sy + NAME_Y_OFFSET
    x2 = x1 + NAME_WIDTH
    y2 = y1 + NAME_HEIGHT
    cv2.rectangle(annotated, (x1, y1), (x2, y2), (255, 0, 0), 2)

# Save
debug_dir = Path("debug_frames")
debug_dir.mkdir(exist_ok=True)
import time
output_path = debug_dir / f"shop_slots_debug_{int(time.time())}.png"
cv2.imwrite(str(output_path), annotated[:, :, :3])
print(f"Saved: {output_path}")

# Also save full screenshot
cv2.imwrite(str(debug_dir / "full_screenshot.png"), screenshot[:, :, :3])
print(f"Saved: {debug_dir / 'full_screenshot.png'}")

# Check if shop slots are within bounds
print("\nBounds check:")
print(f"  Image height: {screenshot.shape[0]}")
print(f"  Max slot_y: {max(sy for _, sy in brd.SHOP_SLOTS)}")
print(f"  Name region bottom: {max(sy for _, sy in brd.SHOP_SLOTS) + NAME_Y_OFFSET + NAME_HEIGHT}")
