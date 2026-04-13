"""
TFT Bot — Debug Overlay

Opens a small cv2 window showing what the bot "sees":
- Red rectangles around detected shop slots
- Champion names above each slot
- Green rectangles around bench champions
- Gold amount text

Toggle: F2 hotkey in main.py
"""

import cv2
import numpy as np

import board as brd


def draw_overlay(screenshot: np.ndarray, shop_results: list, gold: int = -1) -> np.ndarray:
    """
    Draw debug annotations on a screenshot copy.
    Returns the annotated image (resized for display).
    """
    # Work on a copy
    frame = screenshot.copy()
    if len(frame.shape) == 3 and frame.shape[2] == 4:
        frame = cv2.cvtColor(frame, cv2.COLOR_BGRA2BGR)

    # Draw shop slot regions
    for i in range(5):
        slot_x, slot_y = brd.SHOP_SLOTS[i]
        x1 = slot_x - 65
        y1 = slot_y - 45
        x2 = slot_x + 65
        y2 = slot_y + 45

        # Red box for each shop slot
        cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 0, 255), 2)

        # Champion name if detected
        if i < len(shop_results) and shop_results[i]:
            cv2.putText(frame, shop_results[i], (x1, y1 - 5),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 1)
        else:
            cv2.putText(frame, "???", (x1 + 20, y1 - 5),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, (128, 128, 128), 1)

    # Draw bench slot markers
    for i in range(9):
        bx, by = brd.BENCH_SLOTS[i]
        cv2.circle(frame, (bx, by), 8, (0, 255, 255), 2)  # Cyan circles

    # Draw board hex grid
    for (r, c), (hx, hy) in brd.BOARD_HEXES.items():
        cv2.circle(frame, (hx, hy), 5, (255, 200, 0), 1)  # Light blue dots

    # Gold display
    if gold >= 0:
        gx, gy, gw, gh = brd.GOLD_REGION
        cv2.rectangle(frame, (gx, gy), (gx + gw, gy + gh), (0, 215, 255), 2)
        cv2.putText(frame, f"Gold: {gold}", (gx, gy - 5),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 215, 255), 2)

    # Resize for display (50% scale)
    h, w = frame.shape[:2]
    display = cv2.resize(frame, (w // 2, h // 2))

    return display


def show_overlay(display_frame: np.ndarray, window_name: str = "TFT Bot Debug") -> None:
    """Show the overlay in an OpenCV window."""
    cv2.imshow(window_name, display_frame)
    cv2.waitKey(1)  # Non-blocking, just refresh


def close_overlay(window_name: str = "TFT Bot Debug") -> None:
    """Close the overlay window."""
    cv2.destroyWindow(window_name)
