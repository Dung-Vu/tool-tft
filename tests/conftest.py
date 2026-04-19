"""
Pytest configuration and shared fixtures for TFT Bot tests.
"""

import os
import sys
from pathlib import Path

import pytest

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

# Disable actual input sending during tests
os.environ["TFT_BOT_DRY_RUN"] = "1"


@pytest.fixture
def sample_comp_data():
    """Sample comp data for testing."""
    return {
        "name": "Test Comp",
        "champions": ["Aatrox", "Briar", "Caitlyn", "ChoGath", "Ezreal"],
        "carry": "Aatrox",
        "board_positions": {
            "Aatrox": [3, 0],
            "Briar": [3, 1],
            "Caitlyn": [3, 2],
            "ChoGath": [3, 3],
            "Ezreal": [3, 4],
        },
        "level_targets": {
            "stage_2": 4,
            "stage_3": 6,
            "stage_4": 7,
            "stage_5": 8,
        },
        "economy": {
            "strategy": "fast_8",
            "interest_floor": 50,
        },
    }


@pytest.fixture
def sample_snapshot():
    """Sample UISnapshot for testing."""
    from bot_types import UISnapshot, GamePhase, BoardUnitVision, ItemStack

    return UISnapshot(
        phase=GamePhase.PLANNING,
        in_game=True,
        stage="2-1",
        round_key="2-1_pvp",
        timer=25,
        gold=50,
        level=5,
        hp=100,
        shop=["Aatrox", "Briar", None, "Caitlyn", "ChoGath"],
        shop_costs=[1, 1, 0, 1, 1],
        bench=["Ezreal", "Ezreal", None, None, None, None, None, None, None],
        board_units=[
            BoardUnitVision(row=3, col=0, name="Aatrox", star_level=2),
            BoardUnitVision(row=3, col=1, name="Briar", star_level=1),
        ],
        board_occupancy=2,
        items=[
            ItemStack(slot_index=0, name="BFSword", confidence=0.9, occupied=True),
            ItemStack(slot_index=1, name="RecurveBow", confidence=0.85, occupied=True),
        ],
    )


@pytest.fixture
def temp_calibration(tmp_path):
    """Create temporary calibration file for testing."""
    import json

    cal_data = {
        "resolution": [1920, 1080],
        "shop_slots": [[595, 1045], [740, 1045], [885, 1045], [1030, 1045], [1175, 1045]],
        "bench_slots": [[540, 820], [645, 820], [750, 820], [855, 820], [960, 820], [1065, 820], [1170, 820], [1275, 820], [1380, 820]],
        "board_top_left": [420, 450],
        "board_bottom_right": [1150, 790],
        "hex_width": 105,
        "hex_height": 95,
        "board_scan_radius": 42,
    }

    cal_file = tmp_path / "calibration.json"
    cal_file.write_text(json.dumps(cal_data))
    return str(cal_file)
