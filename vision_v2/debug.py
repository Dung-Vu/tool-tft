"""
Vision V2 - Debug Utilities

Debug overlay, screenshot saving, detection visualization.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Optional

import cv2
import numpy as np

from vision_v2.models import (
    UISnapshot,
    ShopSlot,
    BenchSlot,
    ChampionDetection,
    DetectionResult,
)


class DebugOverlay:
    """
    Render debug overlay on screenshots.
    
    Usage:
        overlay = DebugOverlay()
        annotated = overlay.render(screenshot, snapshot)
        cv2.imshow("Debug", annotated)
    """
    
    def __init__(self, enabled: bool = True):
        """
        Initialize debug overlay.
        
        Args:
            enabled: Enable/disable overlay rendering
        """
        self.enabled = enabled
        self.show_detections = True
        self.show_regions = True
        self.show_text = True
        self.show_fps = False
        
        # Colors (BGR)
        self.COLOR_SUCCESS = (0, 255, 0)      # Green
        self.COLOR_WARNING = (0, 255, 255)    # Yellow
        self.COLOR_ERROR = (0, 0, 255)        # Red
        self.COLOR_INFO = (255, 0, 0)         # Blue
        self.COLOR_WHITE = (255, 255, 255)
        
    def render(
        self,
        screenshot: np.ndarray,
        snapshot: Optional[UISnapshot] = None,
        detections: Optional[list[DetectionResult]] = None,
    ) -> np.ndarray:
        """
        Render debug overlay on screenshot.
        
        Args:
            screenshot: Screenshot (BGR)
            snapshot: UI snapshot (optional)
            detections: List of detections (optional)
        
        Returns:
            Annotated screenshot
        """
        if not self.enabled:
            return screenshot
        
        # Copy screenshot
        annotated = screenshot.copy()
        
        # Render detections
        if self.show_detections and detections:
            self._render_detections(annotated, detections)
        
        # Render snapshot info
        if self.show_text and snapshot:
            self._render_snapshot_info(annotated, snapshot)
        
        # Render FPS
        if self.show_fps:
            self._render_fps(annotated)
        
        return annotated
    
    def _render_detections(
        self,
        img: np.ndarray,
        detections: list[DetectionResult],
    ) -> None:
        """Render detection bounding boxes."""
        for det in detections:
            # Choose color based on confidence
            if det.confidence > 0.85:
                color = self.COLOR_SUCCESS
            elif det.confidence > 0.70:
                color = self.COLOR_WARNING
            else:
                color = self.COLOR_ERROR
            
            # Draw bounding box
            x1, y1, x2, y2 = det.bbox
            cv2.rectangle(img, (x1, y1), (x2, y2), color, 2)
            
            # Draw label
            label = f"{det.name} ({det.confidence:.2f})"
            cv2.putText(
                img, label, (x1, y1 - 10),
                cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 1
            )
    
    def _render_snapshot_info(
        self,
        img: np.ndarray,
        snapshot: UISnapshot,
    ) -> None:
        """Render snapshot info (gold, level, stage, HP)."""
        # Top-left info panel
        y_offset = 30
        info_lines = [
            f"Gold: {snapshot.gold}",
            f"Level: {snapshot.level}",
            f"Stage: {snapshot.stage}",
            f"HP: {snapshot.hp}",
            f"Shop: {len(snapshot.shop_slots)} slots",
            f"Bench: {len(snapshot.bench_slots)} slots",
        ]
        
        for line in info_lines:
            cv2.putText(
                img, line, (10, y_offset),
                cv2.FONT_HERSHEY_SIMPLEX, 0.6, self.COLOR_WHITE, 2
            )
            y_offset += 25
    
    def _render_fps(self, img: np.ndarray) -> None:
        """Render FPS counter."""
        # TODO: Implement FPS counter
        pass
    
    def render_shop(
        self,
        img: np.ndarray,
        shop_slots: list[ShopSlot],
    ) -> np.ndarray:
        """
        Render shop slots with champion detections.
        
        Args:
            img: Screenshot with shop region
            shop_slots: Shop slots with detections
        
        Returns:
            Annotated shop region
        """
        annotated = img.copy()
        
        for slot in shop_slots:
            if slot.champion:
                # Draw champion name
                label = f"{slot.champion.name} ({slot.champion.cost}g)"
                color = self._get_cost_color(slot.champion.cost)
                
                cv2.putText(
                    annotated, label,
                    (slot.bbox[0], slot.bbox[1] - 10),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2
                )
                
                # Draw border
                cv2.rectangle(
                    annotated,
                    (slot.bbox[0], slot.bbox[1]),
                    (slot.bbox[2], slot.bbox[3]),
                    color, 2
                )
        
        return annotated
    
    def _get_cost_color(self, cost: int) -> tuple[int, int, int]:
        """Get color for champion cost."""
        colors = {
            1: (130, 130, 130),   # Gray
            2: (255, 100, 100),   # Blue (BGR)
            3: (226, 43, 138),    # Purple (BGR)
            4: (0, 215, 255),     # Gold (BGR)
            5: (0, 69, 255),      # Orange (BGR)
        }
        return colors.get(cost, self.COLOR_WHITE)


def save_debug_screenshot(
    screenshot: np.ndarray,
    snapshot: Optional[UISnapshot] = None,
    output_dir: str = "debug_frames",
    prefix: str = "debug",
) -> str:
    """
    Save debug screenshot with timestamp.
    
    Args:
        screenshot: Screenshot to save
        snapshot: UI snapshot (optional)
        output_dir: Output directory
        prefix: Filename prefix
    
    Returns:
        Saved file path
    """
    # Create output directory
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)
    
    # Generate filename with timestamp
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    filename = f"{prefix}_{timestamp}.png"
    filepath = output_path / filename
    
    # Render overlay if snapshot provided
    if snapshot:
        overlay = DebugOverlay()
        annotated = overlay.render(screenshot, snapshot)
    else:
        annotated = screenshot
    
    # Save screenshot
    cv2.imwrite(str(filepath), annotated)
    
    return str(filepath)


def visualize_detection(
    img: np.ndarray,
    detection: DetectionResult,
    window_name: str = "Detection",
) -> None:
    """
    Show detection in window.
    
    Args:
        img: Image with detection
        detection: Detection result
        window_name: Window title
    """
    overlay = DebugOverlay()
    annotated = overlay.render(img, detections=[detection])
    
    cv2.imshow(window_name, annotated)
    cv2.waitKey(0)
    cv2.destroyAllWindows()


def compare_images(
    img1: np.ndarray,
    img2: np.ndarray,
    title1: str = "Image 1",
    title2: str = "Image 2",
) -> None:
    """
    Show two images side by side.
    
    Args:
        img1: First image
        img2: Second image
        title1: First window title
        title2: Second window title
    """
    # Resize to same size
    height = max(img1.shape[0], img2.shape[0])
    width = img1.shape[1] + img2.shape[1]
    
    # Create combined image
    combined = np.zeros((height, width, 3), dtype=np.uint8)
    
    # Place images
    combined[:img1.shape[0], :img1.shape[1]] = img1
    combined[:img2.shape[0], img1.shape[1]:] = img2
    
    # Add labels
    cv2.putText(
        combined, title1, (10, 30),
        cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 2
    )
    cv2.putText(
        combined, title2, (img1.shape[1] + 10, 30),
        cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 2
    )
    
    cv2.imshow("Comparison", combined)
    cv2.waitKey(0)
    cv2.destroyAllWindows()


if __name__ == "__main__":
    # Test debug overlay
    print("Debug utilities loaded successfully!")
    print("Usage: from vision_v2.debug import DebugOverlay, save_debug_screenshot")
