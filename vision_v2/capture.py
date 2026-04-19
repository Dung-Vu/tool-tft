"""
Vision V2 - Screenshot Capture

Fast screenshot capture using MSS library.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Optional

import mss
import mss.tools
import numpy as np
from PIL import Image


@dataclass
class ScreenshotCapture:
    """
    Screenshot capture utility.
    
    Usage:
        capture = ScreenshotCapture()
        screenshot = capture.capture()
        region = capture.capture_region(bbox)
    """
    monitor: Optional[dict] = None
    
    def __post_init__(self):
        """Initialize monitor after creation."""
        if self.monitor is None:
            self.monitor = self._get_primary_monitor()
    
    def _get_primary_monitor(self) -> dict:
        """Get primary monitor info."""
        with mss.mss() as sct:
            return sct.monitors[0]  # Full virtual screen
    
    def capture(self, monitor: Optional[dict] = None) -> np.ndarray:
        """
        Capture full screen screenshot.
        
        Args:
            monitor: Monitor dict to capture. If None, uses primary monitor.
        
        Returns:
            numpy array in BGR format (OpenCV compatible)
        """
        if monitor is None:
            monitor = self.monitor
        
        with mss.mss() as sct:
            # Capture screenshot
            screenshot = sct.grab(monitor)
            
            # Convert to numpy array (BGRA format)
            img = np.array(screenshot)
            
            # Convert BGRA to BGR (OpenCV format)
            img_bgr = img[:, :, :3]  # Remove alpha channel
            
            return img_bgr
    
    def capture_region(self, bbox: tuple[int, int, int, int]) -> np.ndarray:
        """
        Capture specific region of screen.
        
        Args:
            bbox: Bounding box (x1, y1, width, height)
        
        Returns:
            numpy array in BGR format
        """
        x1, y1, width, height = bbox
        
        monitor = {
            "left": x1,
            "top": y1,
            "width": width,
            "height": height,
        }
        
        with mss.mss() as sct:
            screenshot = sct.grab(monitor)
            img = np.array(screenshot)
            img_bgr = img[:, :, :3]
            
            return img_bgr
    
    def capture_multiple(self, regions: list[tuple[int, int, int, int]]) -> list[np.ndarray]:
        """
        Capture multiple regions efficiently.
        
        Args:
            regions: List of bounding boxes
        
        Returns:
            List of numpy arrays (one per region)
        """
        return [self.capture_region(bbox) for bbox in regions]
    
    def save(self, img: np.ndarray, path: str) -> str:
        """
        Save screenshot to file.
        
        Args:
            img: Screenshot numpy array
            path: Output file path
        
        Returns:
            Saved file path
        """
        # Convert BGR to RGB for PIL
        img_rgb = img[:, :, ::-1]
        
        # Save as PNG
        pil_img = Image.fromarray(img_rgb)
        pil_img.save(path, "PNG")
        
        return path
    
    @property
    def screen_size(self) -> tuple[int, int]:
        """Get screen size (width, height)."""
        if self.monitor:
            return (
                self.monitor.get("width", 1920),
                self.monitor.get("height", 1080),
            )
        return (1920, 1080)


# Convenience functions

_default_capture: Optional[ScreenshotCapture] = None


def get_capture() -> ScreenshotCapture:
    """Get or create default ScreenshotCapture instance."""
    global _default_capture
    if _default_capture is None:
        _default_capture = ScreenshotCapture()
    return _default_capture


def capture_screen() -> np.ndarray:
    """
    Capture full screen screenshot.
    
    Returns:
        numpy array in BGR format
    """
    return get_capture().capture()


def capture_region(bbox: tuple[int, int, int, int]) -> np.ndarray:
    """
    Capture specific region of screen.
    
    Args:
        bbox: Bounding box (x1, y1, width, height)
    
    Returns:
        numpy array in BGR format
    """
    return get_capture().capture_region(bbox)


def capture_screenshot_fast() -> np.ndarray:
    """
    Fast screenshot capture (optimized for repeated calls).
    
    Returns:
        numpy array in BGR format
    """
    capture = get_capture()
    return capture.capture()


# Performance test

if __name__ == "__main__":
    import time
    
    capture = ScreenshotCapture()
    
    # Test single capture
    start = time.perf_counter()
    img = capture.capture()
    elapsed = time.perf_counter() - start
    
    print(f"Screen size: {capture.screen_size}")
    print(f"Image shape: {img.shape}")
    print(f"Capture time: {elapsed*1000:.2f}ms")
    
    # Test multiple captures (performance)
    start = time.perf_counter()
    for _ in range(10):
        capture.capture()
    elapsed = time.perf_counter() - start
    
    print(f"10 captures: {elapsed*1000:.2f}ms ({elapsed/10*1000:.2f}ms avg)")
