"""
Quick capture - captures one frame and saves to debug_frames for analysis.
Run while in TFT game, then share the captured image.
"""
import cv2
import numpy as np
import mss
import os

os.makedirs("debug_frames", exist_ok=True)

with mss.mss() as sct:
    monitor = sct.monitors[1]
    screenshot = np.array(sct.grab(monitor))
    frame = cv2.cvtColor(screenshot, cv2.COLOR_BGRA2BGR)

    import time
    filename = f"debug_frames/capture_{int(time.time())}.png"
    cv2.imwrite(filename, frame)
    print(f"Captured to {filename}")

    # Also save regions for analysis
    import board as brd

    # Show what regions look like
    display = frame.copy()
    for name, (x, y, w, h) in [
        ("GOLD", brd.GOLD_REGION),
        ("LEVEL", brd.LEVEL_REGION),
        ("STAGE", brd.STAGE_REGION),
        ("TIMER", brd.ROUND_TIMER_REGION),
    ]:
        cv2.rectangle(display, (x, y), (x+w, y+h), (0, 255, 0), 2)
        cv2.putText(display, name, (x, y-5), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 1)

    # Show shop slots
    for i, (sx, sy) in enumerate(brd.SHOP_SLOTS):
        cv2.circle(display, (sx, sy), 10, (0, 200, 255), 2)
        cv2.putText(display, str(i), (sx-4, sy-12), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 200, 255), 1)

    debug_file = f"debug_frames/capture_debug_{int(time.time())}.png"
    cv2.imwrite(debug_file, display)
    print(f"Debug annotated to {debug_file}")