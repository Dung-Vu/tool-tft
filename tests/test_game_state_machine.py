import unittest
from unittest.mock import Mock, patch

from bot_types import BoardUnitVision, EconomyPlan, GamePhase, PositioningPlan, UISnapshot
from game_state import GameStateMachine


def _build_comp(carry: str = "KaiSa", strategy: str = "fast_8") -> dict:
    return {
        "name": "Test Comp",
        "champions": ["KaiSa", "Jax", "Leona"],
        "carry": carry,
        "board_positions": {
            "KaiSa": (3, 3),
            "Jax": (3, 5),
            "Leona": (1, 3),
        },
        "economy": {
            "strategy": strategy,
            "interest_floor": 0,
            "roll_down_to": 20,
        },
        "positioning": {
            "default_mode": "default",
            "anti_assassin": False,
            "anti_shroud": False,
        },
    }


class GameStateMachineTests(unittest.TestCase):
    def setUp(self) -> None:
        self.game = GameStateMachine(_build_comp())

    def test_configure_buy_rules_updates_active_targets(self) -> None:
        self.game.configure_buy_rules(
            {
                "mode": "replace",
                "champions": ["BelVeth"],
                "exclude": [],
                "priority": ["BelVeth"],
            }
        )

        self.assertEqual(self.game.buy_targets, {"BelVeth"})
        self.assertEqual(self.game.buy_priority, ["BelVeth"])

    @patch("game_state.inp.click")
    def test_buy_from_shop_tracks_actual_bench_slot(self, mock_click) -> None:
        snapshot = UISnapshot(
            phase=GamePhase.PLANNING,
            in_game=True,
            gold=10,
            level=5,
            board_occupancy=5,
            shop=["KaiSa", None, None, None, None],
            shop_costs=[3, 0, 0, 0, 0],
            bench=[None, "Jax", None, None, None, None, None, None, None],
        )

        bought_units, remaining_gold = self.game._buy_from_shop(snapshot, current_gold=10)

        self.assertEqual(bought_units, ["KaiSa"])
        self.assertEqual(remaining_gold, 7)
        self.assertEqual(snapshot.bench[0], "KaiSa")
        self.assertEqual(self.game.bench_slots[0], "KaiSa")
        mock_click.assert_called_once()

    @patch("game_state.inp.click")
    def test_buy_from_shop_skips_when_gold_is_insufficient(self, mock_click) -> None:
        snapshot = UISnapshot(
            phase=GamePhase.PLANNING,
            in_game=True,
            gold=2,
            level=5,
            board_occupancy=4,
            shop=["KaiSa", None, None, None, None],
            shop_costs=[3, 0, 0, 0, 0],
            bench=[None] * 9,
        )

        bought_units, remaining_gold = self.game._buy_from_shop(snapshot, current_gold=2)

        self.assertEqual(bought_units, [])
        self.assertEqual(remaining_gold, 2)
        mock_click.assert_not_called()

    @patch("game_state.inp.click")
    def test_buy_from_shop_buys_even_when_detected_cost_mismatches_config(self, mock_click) -> None:
        snapshot = UISnapshot(
            phase=GamePhase.PLANNING,
            in_game=True,
            gold=10,
            level=5,
            board_occupancy=4,
            shop=["KaiSa", None, None, None, None],
            shop_costs=[1, 0, 0, 0, 0],
            bench=[None] * 9,
        )

        bought_units, remaining_gold = self.game._buy_from_shop(snapshot, current_gold=10)

        self.assertEqual(bought_units, ["KaiSa"])
        self.assertEqual(remaining_gold, 9)
        mock_click.assert_called_once()

    @patch("game_state.inp.click")
    def test_buy_from_shop_buys_when_bench_and_board_full_if_target_matches(self, mock_click) -> None:
        snapshot = UISnapshot(
            phase=GamePhase.PLANNING,
            in_game=True,
            gold=10,
            level=5,
            board_occupancy=5,
            shop=["KaiSa", None, None, None, None],
            shop_costs=[3, 0, 0, 0, 0],
            bench=["Aatrox", "Briar", "Caitlyn", "ChoGath", "Ezreal", "Jinx", "Milio", "Zoe", "Gnar"],
        )

        bought_units, remaining_gold = self.game._buy_from_shop(snapshot, current_gold=10)

        self.assertEqual(bought_units, ["KaiSa"])
        self.assertEqual(remaining_gold, 7)
        mock_click.assert_called_once()

    def test_carry_completion_target_defaults_to_two_star_for_fast8(self) -> None:
        self.game.copies_owned["KaiSa"] = 2
        self.assertFalse(self.game._carry_completed())

        self.game.copies_owned["KaiSa"] = 3
        self.assertTrue(self.game._carry_completed())

    def test_find_bench_index_uses_slot_state_not_compact_list(self) -> None:
        self.game.bench_slots = [None, None, "Leona", None, "KaiSa", None, None, None, None]
        snapshot = UISnapshot(bench=[None] * 9)

        bench_idx = self.game._find_bench_index(snapshot, "KaiSa")

        self.assertEqual(bench_idx, 4)

    def test_observe_starts_new_round_on_planning_transition_without_ocr_signals(self) -> None:
        snapshot = UISnapshot(
            phase=GamePhase.PLANNING,
            in_game=True,
            round_key="planning:123",
            stage="",
            timer=-1,
            gold=-1,
            level=-1,
            shop=[None, None, None, None, None],
        )

        new_round = self.game.observe(snapshot)

        self.assertTrue(new_round)
        self.assertEqual(self.game.round_count, 1)

    def test_observe_does_not_repeat_round_when_still_planning_without_signals(self) -> None:
        first_snapshot = UISnapshot(
            phase=GamePhase.PLANNING,
            in_game=True,
            round_key="planning:123",
            stage="",
            timer=-1,
            gold=-1,
            level=-1,
            shop=[None, None, None, None, None],
        )
        second_snapshot = UISnapshot(
            phase=GamePhase.PLANNING,
            in_game=True,
            round_key="planning:124",
            stage="",
            timer=-1,
            gold=-1,
            level=-1,
            shop=[None, None, None, None, None],
        )

        first_round = self.game.observe(first_snapshot)
        second_round = self.game.observe(second_snapshot)

        self.assertTrue(first_round)
        self.assertFalse(second_round)
        self.assertEqual(self.game.round_count, 1)

    def test_observe_starts_new_round_when_stage_signal_exists(self) -> None:
        snapshot = UISnapshot(
            phase=GamePhase.PLANNING,
            in_game=True,
            round_key="2-1",
            stage="2-1",
            timer=29,
            gold=10,
            level=4,
            shop=[None, None, None, None, None],
        )

        new_round = self.game.observe(snapshot)

        self.assertTrue(new_round)
        self.assertEqual(self.game.round_count, 1)

    def test_execute_shop_cycle_uses_full_capture_for_final_snapshot_when_requested(self) -> None:
        snapshot = UISnapshot(
            phase=GamePhase.PLANNING,
            in_game=True,
            gold=10,
            level=5,
            shop=["KaiSa", None, None, None, None],
        )
        shop_snapshot = UISnapshot(
            phase=GamePhase.SHOPPING,
            in_game=True,
            gold=10,
            level=5,
            shop=["KaiSa", None, None, None, None],
        )
        full_snapshot = UISnapshot(
            phase=GamePhase.POSITIONING,
            in_game=True,
            gold=10,
            level=5,
            board_units=[BoardUnitVision(row=3, col=3)],
        )

        shop_capture = Mock(return_value=(None, shop_snapshot))
        full_capture = Mock(return_value=(None, full_snapshot))

        with patch.object(
            self.game,
            "_buy_from_shop",
            return_value=([], 10),
        ):
            final_snapshot, _latest_shop = self.game._execute_shop_cycle(
                snapshot,
                shop_capture,
                full_capture,
                EconomyPlan(),
            )

        full_capture.assert_called_once()
        self.assertIs(final_snapshot, full_snapshot)

    def test_execute_shop_cycle_skips_full_capture_when_not_requested(self) -> None:
        snapshot = UISnapshot(
            phase=GamePhase.PLANNING,
            in_game=True,
            gold=10,
            level=5,
            shop=["KaiSa", None, None, None, None],
        )
        shop_snapshot = UISnapshot(
            phase=GamePhase.SHOPPING,
            in_game=True,
            gold=10,
            level=5,
            shop=["KaiSa", None, None, None, None],
        )

        shop_capture = Mock(return_value=(None, shop_snapshot))
        full_capture = Mock()

        with patch.object(
            self.game,
            "_buy_from_shop",
            return_value=([], 10),
        ):
            final_snapshot, _latest_shop = self.game._execute_shop_cycle(
                snapshot,
                shop_capture,
                None,
                EconomyPlan(),
            )

        full_capture.assert_not_called()
        self.assertIs(final_snapshot, shop_snapshot)

    @patch("game_state.inp.drag")
    @patch("game_state.brd.get_board_hex_coords", side_effect=lambda row, col: (row, col))
    def test_handle_positioning_swaps_two_units_when_targets_cross(
        self,
        _mock_hex_coords,
        mock_drag,
    ) -> None:
        self.game.position_priority = ["KaiSa", "Jax"]
        self.game.board_champions = {"KaiSa": (3, 3), "Jax": (3, 5)}
        self.game.last_positioning_plan = PositioningPlan(
            mode="default",
            positions={"KaiSa": (3, 5), "Jax": (3, 3)},
        )
        snapshot = UISnapshot(
            board_units=[
                BoardUnitVision(row=3, col=3),
                BoardUnitVision(row=3, col=5),
            ]
        )

        self.game._handle_positioning(snapshot)

        mock_drag.assert_called_once_with(3, 3, 3, 5)
        self.assertEqual(self.game.board_champions["KaiSa"], (3, 5))
        self.assertEqual(self.game.board_champions["Jax"], (3, 3))


if __name__ == "__main__":
    unittest.main()
