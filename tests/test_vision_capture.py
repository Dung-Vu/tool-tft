import unittest
from unittest.mock import patch

import numpy as np

from bot_types import GamePhase, UISnapshot
from vision_core import capture_shop_snapshot, capture_ui_snapshot


class VisionCaptureTests(unittest.TestCase):
    def test_capture_shop_snapshot_populates_only_shop_fields(self) -> None:
        screenshot = np.zeros((120, 120, 3), dtype=np.uint8)
        base_snapshot = UISnapshot(phase=GamePhase.PLANNING, in_game=True)

        with patch("vision_core.capture_core_snapshot", return_value=base_snapshot), patch(
            "vision_core.read_shop",
            return_value=["KaiSa", None, None, None, None],
        ), patch("vision_core.detect_slot_cost", return_value=3) as mock_detect_cost, patch(
            "vision_core.read_bench"
        ) as mock_read_bench, patch("vision_core.detect_board_state") as mock_detect_board:
            snapshot = capture_shop_snapshot(screenshot, champion_templates={"KaiSa": np.zeros((8, 8, 3), dtype=np.uint8)})

        self.assertEqual(snapshot.phase, GamePhase.SHOPPING)
        self.assertEqual(snapshot.shop[0], "KaiSa")
        self.assertEqual(snapshot.shop_costs, [3, 0, 0, 0, 0])
        mock_detect_cost.assert_called_once()
        mock_read_bench.assert_not_called()
        mock_detect_board.assert_not_called()

    def test_capture_ui_snapshot_detects_costs_only_for_populated_slots(self) -> None:
        screenshot = np.zeros((120, 120, 3), dtype=np.uint8)
        base_snapshot = UISnapshot(phase=GamePhase.PLANNING, in_game=True)

        with patch("vision_core.capture_core_snapshot", return_value=base_snapshot), patch(
            "vision_core.read_shop",
            return_value=["KaiSa", None, "Jax", None, None],
        ), patch(
            "vision_core.detect_slot_cost",
            side_effect=lambda _img, idx, frame_origin=(0, 0): idx + 1,
        ) as mock_detect_cost:
            snapshot = capture_ui_snapshot(
                screenshot,
                champion_templates={},
                include_bench=False,
                include_board=False,
            )

        self.assertEqual(snapshot.shop_costs, [1, 0, 3, 0, 0])
        self.assertEqual([call.args[1] for call in mock_detect_cost.call_args_list], [0, 2])


if __name__ == "__main__":
    unittest.main()
