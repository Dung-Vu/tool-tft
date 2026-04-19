"""Debug template matching"""
import cv2
import numpy as np
from mss import mss
from pathlib import Path

print("Starting debug...")

# Capture
with mss() as sct:
    img = np.array(sct.grab(sct.monitors[1]))
print(f"Screenshot: {img.shape}, dtype: {img.dtype}")

# Load template
tpl = cv2.imread('assets/champions/RekSai.png')
if tpl is not None:
    print(f"Template loaded: {tpl.shape}")
else:
    print("Failed to load template!")

# Save test
Path("debug_frames").mkdir(exist_ok=True)
cv2.imwrite('debug_frames/test.png', img[:, :, :3])
print("Saved test.png")

# Check if file exists
import os
print(f"test.png exists: {os.path.exists('debug_frames/test.png')}")
