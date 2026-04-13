"""
TFT Bot — Digit Template Generator

Generates clean number templates (0-9) for template-based gold/level OCR.
These are rendered once and saved as small PNG files.

Usage:
    python generate_digits.py
"""

import cv2
import numpy as np
import os


OUTPUT_DIR = "assets/digits"

# Font settings matching TFT's gold display (clean, bold)
FONT = cv2.FONT_HERSHEY_SIMPLEX
FONT_SCALE = 1.2
FONT_THICKNESS = 2
FONT_COLOR = (255, 255, 255)  # White text

# Template size
DIGIT_WIDTH = 30
DIGIT_HEIGHT = 40


def main():
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    for digit in range(10):
        # Create black canvas
        canvas = np.zeros((DIGIT_HEIGHT, DIGIT_WIDTH, 3), dtype=np.uint8)

        text = str(digit)
        # Get text size to center it
        (tw, th), baseline = cv2.getTextSize(text, FONT, FONT_SCALE, FONT_THICKNESS)

        # Center text on canvas
        x = (DIGIT_WIDTH - tw) // 2
        y = (DIGIT_HEIGHT + th) // 2

        cv2.putText(canvas, text, (x, y), FONT, FONT_SCALE, FONT_COLOR, FONT_THICKNESS)

        filepath = os.path.join(OUTPUT_DIR, f"{digit}.png")
        cv2.imwrite(filepath, canvas)

    print(f"Generated 10 digit templates in {OUTPUT_DIR}/")

    # Also generate with different sizes for multi-scale matching
    for scale_name, scale in [("small", 0.7), ("large", 1.5)]:
        scale_dir = os.path.join(OUTPUT_DIR, scale_name)
        os.makedirs(scale_dir, exist_ok=True)
        for digit in range(10):
            canvas = np.zeros((int(DIGIT_HEIGHT * scale), int(DIGIT_WIDTH * scale), 3), dtype=np.uint8)
            scaled_font = FONT_SCALE * scale
            (tw, th), _ = cv2.getTextSize(str(digit), FONT, scaled_font, FONT_THICKNESS)
            x = (canvas.shape[1] - tw) // 2
            y = (canvas.shape[0] + th) // 2
            cv2.putText(canvas, str(digit), (x, y), FONT, scaled_font, FONT_COLOR, FONT_THICKNESS)
            cv2.imwrite(os.path.join(scale_dir, f"{digit}.png"), canvas)
        print(f"  + {scale_name} variants ({scale}x)")


if __name__ == "__main__":
    main()
