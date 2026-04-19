"""
Vision V2 - OCR Engine

PaddleOCR-based OCR engine for Vietnamese/English text recognition.
Optimized for TFT UI text (gold, stage, level, champion names).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Optional

import numpy as np

try:
    from paddleocr import PaddleOCR
    PADDLEOCR_AVAILABLE = True
except ImportError:
    PADDLEOCR_AVAILABLE = False
    PaddleOCR = None  # type: ignore


@dataclass
class OCRResult:
    """OCR result with text and confidence."""
    text: str
    confidence: float
    bbox: Optional[tuple[int, int, int, int]] = None


class OCREngine:
    """
    PaddleOCR-based OCR engine.
    
    Features:
    - Vietnamese + English support
    - Fast inference
    - Confidence scoring
    - Text preprocessing/postprocessing
    
    Usage:
        ocr = OCREngine()
        result = ocr.ocr(screenshot_roi)
        text = result.text
    """
    
    def __init__(
        self,
        lang: str = "en",
        use_textline_orientation: bool = True,
        show_log: bool = False,
    ):
        """
        Initialize OCR engine.

        Args:
            lang: Language code ("en" for English, "vi" for Vietnamese)
            use_textline_orientation: Use text line orientation model
            show_log: Show PaddleOCR logs
        """
        self.lang = lang
        self.use_textline_orientation = use_textline_orientation
        self.show_log = show_log
        self._ocr: Optional[PaddleOCR] = None
        
        if not PADDLEOCR_AVAILABLE:
            raise ImportError(
                "PaddleOCR not installed. Install with: pip install paddlepaddle paddleocr"
            )

    @property
    def _paddle_ocr(self) -> PaddleOCR:
        """Lazy-load PaddleOCR instance."""
        if self._ocr is None:
            # PaddleOCR 3.x API
            self._ocr = PaddleOCR(
                lang=self.lang,
                use_textline_orientation=self.use_textline_orientation,
                show_log=self.show_log,
            )
        return self._ocr

    def run_ocr(self, img: np.ndarray) -> list[OCRResult]:
        """
        Run OCR on image.

        Args:
            img: Image numpy array (BGR or RGB)

        Returns:
            List of OCRResult with text, confidence, and bbox
        """
        # Run OCR
        results = self._paddle_ocr.ocr(img, cls=True)
        
        # Parse results
        parsed = []
        if results and results[0]:
            for result in results[0]:
                bbox = result[0]  # [[x1,y1], [x2,y2], [x3,y3], [x4,y4]]
                text = result[1][0]  # Text content
                confidence = result[1][1]  # Confidence score
                
                # Convert bbox to (x1, y1, x2, y2)
                x_coords = [p[0] for p in bbox]
                y_coords = [p[1] for p in bbox]
                bbox_tuple = (
                    min(x_coords),
                    min(y_coords),
                    max(x_coords),
                    max(y_coords),
                )
                
                parsed.append(OCRResult(
                    text=text,
                    confidence=confidence,
                    bbox=bbox_tuple,
                ))
        
        return parsed

    def ocr(self, img: np.ndarray) -> list[OCRResult]:
        """Alias for run_ocr() for backward compatibility."""
        return self.run_ocr(img)

    def ocr_text(self, img: np.ndarray) -> str:
        """
        Extract text from image.
        
        Args:
            img: Image numpy array
        
        Returns:
            Extracted text (first result, or empty string)
        """
        results = self.ocr(img)
        if results:
            return results[0].text
        return ""
    
    def ocr_number(self, img: np.ndarray) -> int:
        """
        Extract number from image (gold, level, HP).
        
        Args:
            img: Image numpy array
        
        Returns:
            Extracted number (0 if failed)
        """
        text = self.ocr_text(img)
        # Remove non-digit characters
        digits = re.sub(r"[^0-9]", "", text)
        if digits:
            return int(digits)
        return 0
    
    def ocr_gold(self, img: np.ndarray) -> int:
        """
        Extract gold amount from image.
        
        Args:
            img: Gold region ROI
        
        Returns:
            Gold amount (0 if failed)
        """
        return self.ocr_number(img)
    
    def ocr_stage(self, img: np.ndarray) -> str:
        """
        Extract stage from image (e.g., "2-1").
        
        Args:
            img: Stage region ROI
        
        Returns:
            Stage string (empty if failed)
        """
        text = self.ocr_text(img)
        # Clean stage text
        # Expected format: "2-1" or "2 - 1"
        text = text.strip()
        
        # Remove common OCR errors
        text = text.replace("–", "-")  # En dash
        text = text.replace("—", "-")  # Em dash
        text = text.replace(" ", "")   # Remove spaces
        
        # Validate format (X-Y)
        if re.match(r"^\d+-\d+$", text):
            return text
        
        return ""
    
    def ocr_level(self, img: np.ndarray) -> int:
        """
        Extract level from image.
        
        Args:
            img: Level region ROI
        
        Returns:
            Level number (0 if failed)
        """
        return self.ocr_number(img)
    
    def ocr_champion_name(self, img: np.ndarray) -> str:
        """
        Extract champion name from shop/bench slot.
        
        Args:
            img: Champion name ROI
        
        Returns:
            Champion name (empty if failed)
        """
        text = self.ocr_text(img)
        
        # Clean champion name
        # Remove special characters, keep alphanumeric
        text = re.sub(r"[^a-zA-Z0-9']", "", text)
        
        # Capitalize properly (e.g., "Kai'sa" not "KAi'SA")
        text = text.title()
        
        return text
    
    @staticmethod
    def preprocess_for_ocr(img: np.ndarray) -> np.ndarray:
        """
        Preprocess image for better OCR accuracy.
        
        Args:
            img: Input image (BGR)
        
        Returns:
            Preprocessed image
        """
        # Convert to grayscale
        if len(img.shape) == 3:
            gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        else:
            gray = img.copy()
        
        # Apply threshold (binarize)
        _, binary = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        
        # Denoise
        denoised = cv2.fastNlMeansDenoising(binary, None, 10, 7, 21)
        
        # Convert back to BGR (PaddleOCR expects 3 channels)
        result = cv2.cvtColor(denoised, cv2.COLOR_GRAY2BGR)
        
        return result


# Import cv2 for preprocessing (only if needed)
try:
    import cv2
except ImportError:
    cv2 = None  # type: ignore


# Convenience functions

_default_ocr: Optional[OCREngine] = None


def get_ocr_engine() -> OCREngine:
    """Get or create default OCREngine instance."""
    global _default_ocr
    if _default_ocr is None:
        if not PADDLEOCR_AVAILABLE:
            raise ImportError("PaddleOCR not installed")
        _default_ocr = OCREngine()
    return _default_ocr


def ocr_text(img: np.ndarray) -> str:
    """Extract text from image."""
    return get_ocr_engine().ocr_text(img)


def ocr_champion_name(img: np.ndarray) -> str:
    """Extract champion name from image."""
    return get_ocr_engine().ocr_champion_name(img)


def ocr_gold(img: np.ndarray) -> int:
    """Extract gold amount from image."""
    return get_ocr_engine().ocr_gold(img)


def ocr_stage(img: np.ndarray) -> str:
    """Extract stage from image."""
    return get_ocr_engine().ocr_stage(img)


def ocr_level(img: np.ndarray) -> int:
    """Extract level from image."""
    return get_ocr_engine().ocr_level(img)


# Fallback: Simple template-based OCR (when PaddleOCR fails)

class SimpleOCR:
    """
    Simple fallback OCR using template matching.
    
    Only works for digits (0-9) and simple text.
    Used when PaddleOCR is not available.
    """
    
    def __init__(self):
        """Initialize simple OCR."""
        self.digit_templates: dict[int, np.ndarray] = {}
    
    def load_digit_templates(self, path: str) -> None:
        """Load digit templates from folder."""
        import os
        import cv2
        
        for i in range(10):
            template_path = os.path.join(path, f"{i}.png")
            if os.path.exists(template_path):
                template = cv2.imread(template_path, cv2.IMREAD_GRAYSCALE)
                self.digit_templates[i] = template
    
    def ocr_digit(self, img: np.ndarray) -> int:
        """Recognize single digit from image."""
        import cv2
        
        if not self.digit_templates:
            return 0
        
        best_match = 0
        best_score = 0.0
        
        for digit, template in self.digit_templates.items():
            # Template matching
            result = cv2.matchTemplate(img, template, cv2.TM_CCOEFF_NORMED)
            score = result.max()
            
            if score > best_score:
                best_score = score
                best_match = digit
        
        # Return digit if confidence is high enough
        if best_score > 0.7:
            return best_match
        
        return -1  # Unknown


if __name__ == "__main__":
    # Test OCR engine
    if PADDLEOCR_AVAILABLE:
        print("PaddleOCR available")
        ocr = OCREngine()

        # Test with sample image
        test_img = np.zeros((100, 200, 3), dtype=np.uint8)
        test_img[:] = (255, 255, 255)  # White background

        results = ocr.run_ocr(test_img)
        print(f"OCR results (blank image): {results}")
        print("Note: Blank image should return empty results")
    else:
        print("PaddleOCR NOT available - install with: pip install paddlepaddle paddleocr")
