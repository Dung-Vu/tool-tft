"""
Vision V2 - Template Matching

OpenCV-based template matching for champion/item detection.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import cv2
import numpy as np


@dataclass
class TemplateMatch:
    """Template match result."""
    name: str
    confidence: float
    location: tuple[int, int]
    bbox: tuple[int, int, int, int]


class TemplateMatcher:
    """
    Template matcher using OpenCV.
    
    Usage:
        matcher = TemplateMatcher("assets/champions/")
        result = matcher.match(screenshot_roi)
    """
    
    def __init__(self, template_dir: str, threshold: float = 0.85):
        """
        Initialize template matcher.
        
        Args:
            template_dir: Directory containing template images
            threshold: Match confidence threshold (0.0-1.0)
        """
        self.template_dir = Path(template_dir)
        self.threshold = threshold
        self.templates: dict[str, np.ndarray] = {}
        
        self._load_templates()
    
    def _load_templates(self) -> None:
        """Load all templates from directory."""
        if not self.template_dir.exists():
            raise FileNotFoundError(f"Template directory not found: {self.template_dir}")
        
        for path in self.template_dir.glob("*.png"):
            name = path.stem  # Filename without extension
            template = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE)
            if template is not None:
                self.templates[name] = template
        
        print(f"Loaded {len(self.templates)} templates from {self.template_dir}")
    
    def match(self, img: np.ndarray) -> list[TemplateMatch]:
        """
        Match image against all templates.
        
        Args:
            img: Image to match (grayscale)
        
        Returns:
            List of TemplateMatch results
        """
        if len(img.shape) == 3:
            gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        else:
            gray = img.copy()
        
        results = []
        
        for name, template in self.templates.items():
            # Resize template to match image size if needed
            if template.shape != gray.shape:
                template_resized = cv2.resize(template, (gray.shape[1], gray.shape[0]))
            else:
                template_resized = template
            
            # Skip if template is larger than image
            if template_resized.shape[0] > gray.shape[0] or template_resized.shape[1] > gray.shape[1]:
                continue
            
            # Template matching
            result = cv2.matchTemplate(gray, template_resized, cv2.TM_CCOEFF_NORMED)
            confidence = result.max()
            
            if confidence >= self.threshold:
                # Get location of best match
                location = np.unravel_index(result.argmax(), result.shape)
                h, w = template_resized.shape
                
                match = TemplateMatch(
                    name=name,
                    confidence=confidence,
                    location=(location[1], location[0]),  # (x, y)
                    bbox=(location[1], location[0], location[1] + w, location[0] + h),
                )
                results.append(match)
        
        # Sort by confidence (descending)
        results.sort(key=lambda x: x.confidence, reverse=True)
        
        return results
    
    def match_best(self, img: np.ndarray) -> Optional[TemplateMatch]:
        """
        Get best matching template.
        
        Args:
            img: Image to match
        
        Returns:
            Best TemplateMatch or None
        """
        results = self.match(img)
        return results[0] if results else None
    
    def reload_templates(self) -> None:
        """Reload all templates from directory."""
        self.templates.clear()
        self._load_templates()
    
    def add_template(self, name: str, template: np.ndarray) -> None:
        """
        Add template dynamically.
        
        Args:
            name: Template name
            template: Template image
        """
        if len(template.shape) == 3:
            template = cv2.cvtColor(template, cv2.COLOR_BGR2GRAY)
        self.templates[name] = template


# Convenience functions

_default_matcher: Optional[TemplateMatcher] = None


def get_template_matcher(template_dir: str) -> TemplateMatcher:
    """Get or create TemplateMatcher instance."""
    global _default_matcher
    if _default_matcher is None or _default_matcher.template_dir != Path(template_dir):
        _default_matcher = TemplateMatcher(template_dir)
    return _default_matcher


def match_template(img: np.ndarray, template: np.ndarray, threshold: float = 0.85) -> float:
    """
    Match single template against image.
    
    Args:
        img: Image to match
        template: Template image
        threshold: Confidence threshold
    
    Returns:
        Confidence score (0.0-1.0)
    """
    if len(img.shape) == 3:
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    else:
        gray = img.copy()
    
    if len(template.shape) == 3:
        template = cv2.cvtColor(template, cv2.COLOR_BGR2GRAY)
    
    # Skip if template is larger than image
    if template.shape[0] > gray.shape[0] or template.shape[1] > gray.shape[1]:
        return 0.0
    
    # Template matching
    result = cv2.matchTemplate(gray, template, cv2.TM_CCOEFF_NORMED)
    return float(result.max())


def match_champion(
    img: np.ndarray,
    champion_templates_dir: str = "assets/champions/",
    threshold: float = 0.85,
) -> Optional[TemplateMatch]:
    """
    Match champion template.
    
    Args:
        img: Champion slot ROI
        champion_templates_dir: Directory with champion templates
        threshold: Confidence threshold
    
    Returns:
        TemplateMatch or None
    """
    matcher = get_template_matcher(champion_templates_dir)
    return matcher.match_best(img)


if __name__ == "__main__":
    # Test template matching
    import sys
    
    if len(sys.argv) > 1:
        template_dir = sys.argv[1]
    else:
        template_dir = "assets/champions/"
    
    if os.path.exists(template_dir):
        matcher = TemplateMatcher(template_dir)
        print(f"Loaded {len(matcher.templates)} templates")
    else:
        print(f"Template directory not found: {template_dir}")
