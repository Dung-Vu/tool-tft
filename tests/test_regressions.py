import io
import json
import unittest
from unittest.mock import patch

import config
from bot_types import BoardUnitVision, GamePhase, UISnapshot
from data_fusion import DataFusionEngine
from game_state import GameStateMachine
from lcu_connector import LCUConnector


class _FakeLCU:
    connected = False

    def in_game(self) -> bool:
        return True


class RegressionTests(unittest.TestCase):
    def test_default_custom_comp_loads_and_uses_supported_rows(self) -> None:
        comp = config.load_comp("comps/custom_comp.json")

        self.assertEqual(comp["name"], "KaiSa Fast 8")
        self.assertTrue(all(0 <= row <= 3 for row, _col in comp["board_positions"].values()))

    def test_board_positions_are_preserved_when_loading(self) -> None:
        """Set 17 board uses rows 0-5, positions should NOT be modified."""
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory() as temp_dir:
            comp_path = Path(temp_dir) / "board_test.json"
            comp_path.write_text(
                json.dumps(
                    {
                        "name": "Test",
                        "champions": ["KaiSa", "Leona"],
                        "carry": "KaiSa",
                        "board_positions": {
                            "KaiSa": [5, 3],
                            "Leona": [4, 2],
                        },
                        "item_priority": {
                            "KaiSa": ["InfinityEdge"]
                        },
                    }
                ),
                encoding="utf-8",
            )

            comp = config.load_comp(str(comp_path))

        # Positions should be preserved as-is (rows 0-5 are valid in Set 17)
        self.assertEqual(comp["board_positions"]["KaiSa"], (5, 3))
        self.assertEqual(comp["board_positions"]["Leona"], (4, 2))

    def test_data_fusion_uses_snapshot_cache_when_lcu_is_unavailable(self) -> None:
        fusion = DataFusionEngine(lcu=_FakeLCU())
        snapshot = UISnapshot(
            gold=27,
            hp=84,
            level=6,
            shop=["KaiSa", None, None, None, None],
            shop_costs=[3, 0, 0, 0, 0],
        )

        fusion.update_from_snapshot(snapshot)

        self.assertEqual(fusion.get_gold(), 27)
        self.assertEqual(fusion.get_hp(), 84)
        self.assertEqual(fusion.get_level(), 6)
        self.assertEqual(fusion.get_shop(), ["KaiSa", None, None, None, None])
        self.assertEqual(fusion.get_shop_costs(), [3, 0, 0, 0, 0])

    def test_game_state_observe_falls_back_to_snapshot_gold_and_seeds_board_tracking(self) -> None:
        fusion = DataFusionEngine(lcu=_FakeLCU())
        comp = config.load_comp("comps/custom_comp.json")
        game = GameStateMachine(comp, champion_templates={}, data_fusion=fusion)
        snapshot = UISnapshot(
            phase=GamePhase.SHOPPING,
            in_game=True,
            stage="3-2",
            round_key="3-2",
            gold=23,
            bench=["KaiSa", None, None, None, None, None, None, None, None],
            board_units=[
                BoardUnitVision(row=3, col=3, name="KaiSa", star_level=2),
                BoardUnitVision(row=0, col=3, name="Leona", star_level=1),
            ],
            board_occupancy=2,
        )

        game.observe(snapshot)

        self.assertEqual(game.gold, 23)
        self.assertEqual(game.board_champions["KaiSa"], (3, 3))
        self.assertEqual(game.board_champions["Leona"], (0, 3))
        self.assertEqual(game.copies_owned["KaiSa"], 2)

    def test_lcu_lockfile_old_format_is_parsed_correctly(self) -> None:
        connector = LCUConnector()

        with patch("os.path.exists", return_value=True), patch(
            "builtins.open",
            return_value=io.StringIO("12345:2999:secret-token:https"),
        ):
            creds = connector.get_lockfile()

        self.assertEqual(
            creds,
            {
                "process_id": 12345,
                "port": 2999,
                "token": "secret-token",
                "protocol": "https",
            },
        )


if __name__ == "__main__":
    unittest.main()
