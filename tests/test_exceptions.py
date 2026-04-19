"""
Tests for custom exceptions module.
"""

from exceptions import (
    TFTBotError,
    VisionError,
    OCRError,
    TemplateMatchError,
    CalibrationError,
    LCUConnectionError,
    LCURequestError,
    GameStateError,
    PhaseDetectionError,
    BoardGeometryError,
    InputError,
    ConfigurationError,
    CompLoadError,
    ItemRecipeError,
    DataFusionError,
)


class TestExceptionHierarchy:
    """Test that exceptions form proper hierarchy."""

    def test_tft_bot_error_is_base(self):
        """TFTBotError should be base for all exceptions."""
        assert TFTBotError.__bases__ == (Exception,)

    def test_vision_errors_inherit_from_tft_bot_error(self):
        """Vision errors should inherit from TFTBotError."""
        assert issubclass(VisionError, TFTBotError)
        assert issubclass(OCRError, VisionError)
        assert issubclass(TemplateMatchError, VisionError)

    def test_calibration_error_inherits(self):
        """CalibrationError should inherit from TFTBotError."""
        assert issubclass(CalibrationError, TFTBotError)

    def test_lcu_errors_inherit(self):
        """LCU errors should inherit from TFTBotError."""
        assert issubclass(LCUConnectionError, TFTBotError)
        assert issubclass(LCURequestError, LCUConnectionError)

    def test_game_state_errors_inherit(self):
        """Game state errors should inherit from TFTBotError."""
        assert issubclass(GameStateError, TFTBotError)
        assert issubclass(PhaseDetectionError, GameStateError)

    def test_board_geometry_error_inherits(self):
        """BoardGeometryError should inherit from TFTBotError."""
        assert issubclass(BoardGeometryError, TFTBotError)

    def test_input_error_inherits(self):
        """Input errors should inherit from TFTBotError."""
        assert issubclass(InputError, TFTBotError)

    def test_configuration_errors_inherit(self):
        """Configuration errors should inherit from TFTBotError."""
        assert issubclass(ConfigurationError, TFTBotError)
        assert issubclass(CompLoadError, ConfigurationError)
        assert issubclass(ItemRecipeError, ConfigurationError)

    def test_data_fusion_error_inherits(self):
        """DataFusionError should inherit from TFTBotError."""
        assert issubclass(DataFusionError, TFTBotError)


class TestExceptionMessages:
    """Test exception messages and details."""

    def test_tft_bot_error_with_message(self):
        """TFTBotError should store message."""
        err = TFTBotError("test error")
        assert err.message == "test error"
        assert str(err) == "test error"

    def test_tft_bot_error_with_details(self):
        """TFTBotError should store details dict."""
        details = {"key": "value", "count": 42}
        err = TFTBotError("test error", details=details)
        assert err.details == details

    def test_lcu_request_error_has_endpoint_and_status(self):
        """LCURequestError should store endpoint and status code."""
        err = LCURequestError("request failed", endpoint="/lol-summoner/v1/current-summoner", status_code=404)
        assert err.endpoint == "/lol-summoner/v1/current-summoner"
        assert err.status_code == 404
