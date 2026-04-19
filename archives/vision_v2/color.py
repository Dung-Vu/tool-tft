"""
Vision V2 - Color Detection

Detect cost borders and colored UI elements.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Tuple

import cv2
import numpy as np


# TFT Set 17 Cost Colors (RGB)
# These are approximate - may need calibration
COST_COLORS = {
    1: (130, 130, 130),   # Gray
    2: (30, 144, 255),    # Blue
    3: (138, 43, 226),    # Purple
    4: (255, 215, 0),     # Gold
    5: (255, 69, 0),      # Orange/Red
}

# Color tolerance for matching
COLOR_TOLERANCE = 40  # Euclidean distance in RGB space


@dataclass
class ColorMatch:
    """Color detection result."""
    cost: int
    confidence: float
    color_rgb: Tuple[int, int, int]


class ColorDetector:
    """
    Detect colors in UI elements (cost borders, HP bars, etc.).
    
    Usage:
        detector = ColorDetector()
        cost = detector.detect_cost_cost(border_roi)
    """
    
    def __init__(self, cost_colors: Optional[dict[int, Tuple[int, int, int]]] = None):
        """
        Initialize color detector.
        
        Args:
            cost_colors: Dict mapping cost to RGB color
        """
        self.cost_colors = cost_colors or COST_COLORS
        self.color_tolerance = COLOR_TOLERANCE
    
    def detect_cost_color(self, border_roi: np.ndarray) -> int:
        """
        Detect champion cost from border color.
        
        Args:
            border_roi: Border region of interest
        
        Returns:
            Cost (1-5) or 0 if unknown
        """
        # Get average color of border
        avg_color = self._get_average_color(border_roi)
        
        # Match against known cost colors
        best_cost = 0
        best_distance = float('inf')
        
        for cost, color in self.cost_colors.items():
            distance = self._color_distance(avg_color, color)
            if distance < best_distance and distance <= self.color_tolerance:
                best_distance = distance
                best_cost = cost
        
        return best_cost
    
    def detect_border_color(self, img: np.ndarray) -> Optional[np.ndarray]:
        """
        Detect colored border in image.
        
        Args:
            img: Image with potential colored border
        
        Returns:
            Border ROI or None
        """
        if len(img.shape) == 3:
            # Convert to HSV for better color segmentation
            hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
        else:
            return None
        
        # Define range of saturated colors (borders are usually saturated)
        lower_color = np.array([0, 50, 50])
        upper_color = np.array([20, 255, 255])
        
        # Threshold the HSV image
        mask = cv2.inRange(hsv, lower_color, upper_color)
        
        # Find contours
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        if contours:
            # Get largest contour (assumed to be border)
            largest = max(contours, key=cv2.contourArea)
            x, y, w, h = cv2.boundingRect(largest)
            return img[y:y+h, x:x+w]
        
        return None
    
    def detect_color_in_range(
        self,
        img: np.ndarray,
        lower: Tuple[int, int, int],
        upper: Tuple[int, int, int],
    ) -> bool:
        """
        Check if color in image is within range.
        
        Args:
            img: Image to check
            lower: Lower RGB bound
            upper: Upper RGB bound
        
        Returns:
            True if color in range
        """
        avg_color = self._get_average_color(img)
        
        return (
            lower[0] <= avg_color[0] <= upper[0] and
            lower[1] <= avg_color[1] <= upper[1] and
            lower[2] <= avg_color[2] <= upper[2]
        )
    
    def _get_average_color(self, img: np.ndarray) -> Tuple[int, int, int]:
        """
        Get average color of image.
        
        Args:
            img: Image (BGR or grayscale)
        
        Returns:
            Average color as (R, G, B) tuple
        """
        if len(img.shape) == 3:
            # BGR to RGB
            avg_bgr = np.mean(img, axis=(0, 1))
            return (int(avg_bgr[2]), int(avg_bgr[1]), int(avg_bgr[0]))
        else:
            # Grayscale - convert to RGB
            gray_value = int(np.mean(img))
            return (gray_value, gray_value, gray_value)
    
    def _color_distance(
        self,
        color1: Tuple[int, int, int],
        color2: Tuple[int, int, int],
    ) -> float:
        """
        Calculate Euclidean distance between two colors.
        
        Args:
            color1: First RGB color
            color2: Second RGB color
        
        Returns:
            Euclidean distance
        """
        return np.sqrt(
            (color1[0] - color2[0]) ** 2 +
            (color1[1] - color2[1]) ** 2 +
            (color1[2] - color2[2]) ** 2
        )
    
    def calibrate_cost_colors(self, samples: dict[int, np.ndarray]) -> None:
        """
        Calibrate cost colors from samples.
        
        Args:
            samples: Dict mapping cost to border ROI sample
        """
        for cost, roi in samples.items():
            avg_color = self._get_average_color(roi)
            self.cost_colors[cost] = avg_color
            print(f"Calibrated cost {cost}: {avg_color}")


# Convenience functions

_default_detector: Optional[ColorDetector] = None


def get_color_detector() -> ColorDetector:
    """Get or create ColorDetector instance."""
    global _default_detector
    if _default_detector is None:
        _default_detector = ColorDetector()
    return _default_detector


def detect_cost_color(border_roi: np.ndarray) -> int:
    """
    Detect champion cost from border color.
    
    Args:
        border_roi: Border region of interest
    
    Returns:
        Cost (1-5) or 0 if unknown
    """
    return get_color_detector().detect_cost_color(border_roi)


def detect_border_color(img: np.ndarray) -> Optional[np.ndarray]:
    """
    Detect colored border in image.
    
    Args:
        img: Image with potential colored border
    
    Returns:
        Border ROI or None
    """
    return get_color_detector().detect_border_color(img)


# HSV Color ranges for common TFT UI elements

HSV_RANGES = {
    # (lower_hsv, upper_hsv)
    "gold": ((20, 100, 100), (35, 255, 255)),      # Gold (xp bar, gold border)
    "green": ((40, 100, 100), (70, 255, 255)),     # Green (gold box, health)
    "blue": ((100, 100, 100), (130, 255, 255)),    # Blue (2-cost border)
    "purple": ((130, 100, 100), (160, 255, 255)),  # Purple (3-cost border)
    "red": ((0, 100, 100), (15, 255, 255)),        # Red (5-cost border, low HP)
    "gray": ((0, 0, 50), (20, 50, 200)),           # Gray (1-cost border)
}


def detect_color_by_hsv(
    img: np.ndarray,
    color_name: str,
) -> bool:
    """
    Detect if image contains specific color by HSV range.
    
    Args:
        img: Image (BGR)
        color_name: Color name from HSV_RANGES
    
    Returns:
        True if color detected
    """
    if color_name not in HSV_RANGES:
        return False
    
    lower_hsv, upper_hsv = HSV_RANGES[color_name]
    
    # Convert to HSV
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    
    # Create mask
    lower = np.array(lower_hsv, dtype=np.uint8)
    upper = np.array(upper_hsv, dtype=np.uint8)
    mask = cv2.inRange(hsv, lower, upper)
    
    # Check if any pixels match
    return np.sum(mask > 0) > 0


if __name__ == "__main__":
    # Test color detection
    detector = ColorDetector()
    
    # Test with sample colors
    test_colors = {
        1: (130, 130, 130),
        2: (30, 144, 255),
        3: (138, 43, 226),
        4: (255, 215, 0),
        5: (255, 69, 0),
    }
    
    print("Cost color detection test:")
    for cost, color in test_colors.items():
        # Create sample image with color
        sample = np.zeros((50, 50, 3), dtype=np.uint8)
        sample[:] = (color[2], color[1], color[0])  # BGR
        
        detected = detector.detect_cost_color(sample)
        status = "✓" if detected == cost else "✗"
        print(f"  {status} Cost {cost}: {color} -> Detected: {detected}")
