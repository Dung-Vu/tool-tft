"""
TFT Bot Custom Exceptions

Centralized exception hierarchy for better error handling and debugging.
"""

from __future__ import annotations


class TFTBotError(Exception):
    """Base exception for all TFT Bot errors."""

    def __init__(self, message: str = "", details: dict | None = None):
        super().__init__(message)
        self.message = message
        self.details = details or {}


class VisionError(TFTBotError):
    """Raised when vision processing fails."""

    pass


class OCRError(VisionError):
    """Raised when OCR processing fails."""

    pass


class TemplateMatchError(VisionError):
    """Raised when template matching fails."""

    pass


class CalibrationError(TFTBotError):
    """Raised when calibration is invalid or missing."""

    pass


class LCUConnectionError(TFTBotError):
    """Raised when LCU API connection fails."""

    pass


class LCURequestError(LCUConnectionError):
    """Raised when an LCU API request fails."""

    def __init__(self, message: str = "", endpoint: str = "", status_code: int = 0):
        super().__init__(message)
        self.endpoint = endpoint
        self.status_code = status_code


class GameStateError(TFTBotError):
    """Raised when game state is invalid or unexpected."""

    pass


class PhaseDetectionError(GameStateError):
    """Raised when phase detection fails."""

    pass


class BoardGeometryError(TFTBotError):
    """Raised when board geometry calculations fail."""

    pass


class InputError(TFTBotError):
    """Raised when input operations fail."""

    pass


class InputRetryExhaustedError(InputError):
    """Raised when input retry limit is exceeded."""

    pass


class ConfigurationError(TFTBotError):
    """Raised when configuration is invalid."""

    pass


class CompLoadError(ConfigurationError):
    """Raised when comp file loading fails."""

    pass


class ItemRecipeError(ConfigurationError):
    """Raised when item recipe lookup fails."""

    pass


class DataFusionError(TFTBotError):
    """Raised when data fusion fails."""

    pass
