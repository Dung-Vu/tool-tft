"""
Tests for board resolution scaling functions.
"""

from board import (
    get_scale_factor,
    scale_coordinate,
    scale_region,
    get_resolution_config,
    get_uncalibrated_resolution_warning,
    BASE_RESOLUTION,
)
from unittest.mock import patch


class TestScaleFactor:
    """Test scale factor calculation."""

    def test_base_resolution_scale_is_one(self):
        """Scale factor for base resolution should be 1.0."""
        scale = get_scale_factor(BASE_RESOLUTION)
        assert scale == 1.0

    def test_4k_resolution_scale(self):
        """Scale factor for 4K should be about 2.0."""
        scale = get_scale_factor((3840, 2160))
        assert 1.9 < scale < 2.1

    def test_1440p_resolution_scale(self):
        """Scale factor for 1440p (2560x1440) should be 1.333."""
        scale = get_scale_factor((2560, 1440))
        # 2560/1920 = 1.333, 1440/1080 = 1.333
        assert 1.3 < scale < 1.4

    def test_scale_is_cached(self):
        """Scale factor should be cached for same resolution."""
        scale1 = get_scale_factor((1920, 1080))
        scale2 = get_scale_factor((1920, 1080))
        assert scale1 == scale2


class TestScaleCoordinate:
    """Test coordinate scaling."""

    def test_no_scale_returns_same(self):
        """Scaled coordinate at base resolution should be same."""
        x, y = scale_coordinate(100, 200, scale=1.0)
        assert x == 100
        assert y == 200

    def test_scaled_coordinate(self):
        """Scaled coordinate should multiply by scale factor."""
        x, y = scale_coordinate(100, 200, scale=2.0)
        assert x == 200
        assert y == 400

    def test_scaled_coordinate_rounds_int(self):
        """Scaled coordinate should round to int."""
        x, y = scale_coordinate(100, 200, scale=1.5)
        assert x == 150
        assert y == 300


class TestScaleRegion:
    """Test region rectangle scaling."""

    def test_no_scale_returns_same(self):
        """Scaled region at base resolution should be same."""
        region = (100, 200, 300, 400)
        result = scale_region(region, scale=1.0)
        assert result == region

    def test_scaled_region(self):
        """Scaled region should multiply all values by scale factor."""
        region = (100, 200, 300, 400)
        result = scale_region(region, scale=2.0)
        assert result == (200, 400, 600, 800)


class TestResolutionConfig:
    """Test resolution configuration."""

    def test_get_resolution_config_returns_dict(self):
        """get_resolution_config should return a dict."""
        config = get_resolution_config()
        assert isinstance(config, dict)

    def test_config_contains_expected_keys(self):
        """Config should contain resolution and scale info."""
        config = get_resolution_config()
        assert "current_resolution" in config
        assert "base_resolution" in config
        assert "scale_factor" in config
        assert "calibration_active" in config

    def test_base_resolution_is_1920x1080(self):
        """BASE_RESOLUTION should be 1920x1080."""
        assert BASE_RESOLUTION == (1920, 1080)

    def test_uncalibrated_non_base_resolution_returns_warning(self):
        with patch("board.has_calibration", return_value=False):
            warning = get_uncalibrated_resolution_warning((2560, 1440))

        assert warning is not None
        assert "2560x1440" in warning
        assert "1920x1080" in warning

    def test_base_resolution_does_not_warn_without_calibration(self):
        with patch("board.has_calibration", return_value=False):
            warning = get_uncalibrated_resolution_warning(BASE_RESOLUTION)

        assert warning is None
