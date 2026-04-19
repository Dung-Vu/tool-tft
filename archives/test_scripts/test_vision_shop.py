"""
Test vision_core.read_shop() with OCR
"""
import time
import numpy as np
from mss import mss

import vision_core
import config

# Load OCR
print("Loading EasyOCR...")
import easyocr
reader = easyocr.Reader(['en'], gpu=False, verbose=False)
print("[OK] EasyOCR loaded")

# Load comp
comp = config.load_comp("comps/nova_graves.json")
allowed = set(comp["champions"])
templates = vision_core.load_champion_templates("assets/champions", allowed_names=allowed)
print(f"[OK] Templates: {len(templates)}")

# Wait
print("\nCapturing in 3 seconds...")
print("Make sure you are in SHOP PHASE (planning)")
for i in range(3, 0, -1):
    print(f"  {i}...")
    time.sleep(1)

# Capture
with mss() as sct:
    screenshot = np.array(sct.grab(sct.monitors[1]))

print(f"\n[OK] Screenshot: {screenshot.shape}")

# Test with OCR
print("\n" + "=" * 60)
print("TEST 1: read_shop() WITH OCR")
print("=" * 60)
results_ocr = vision_core.read_shop(
    screenshot,
    templates,
    use_ocr=True,
    ocr_reader=reader,
    frame_origin=(0, 0)
)
print(f"\n  Results: {results_ocr}")
print(f"  Detected: {sum(1 for r in results_ocr if r)}/5")

# Test without OCR
print("\n" + "=" * 60)
print("TEST 2: read_shop() WITHOUT OCR (template only)")
print("=" * 60)
results_tpl = vision_core.read_shop(
    screenshot,
    templates,
    use_ocr=False,
    frame_origin=(0, 0)
)
print(f"\n  Results: {results_tpl}")
print(f"  Detected: {sum(1 for r in results_tpl if r)}/5")

# Summary
print("\n" + "=" * 60)
print("SUMMARY")
print("=" * 60)
print(f"  With OCR:    {results_ocr}")
print(f"  Without OCR: {results_tpl}")
