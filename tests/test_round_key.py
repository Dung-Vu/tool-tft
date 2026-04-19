import unittest

from bot_types import GamePhase, UISnapshot
from vision import _build_round_key


class RoundKeyTests(unittest.TestCase):
    def test_stage_always_wins(self) -> None:
        round_key = _build_round_key(
            stage="3-2",
            timer=25,
            previous_snapshot=None,
            phase=GamePhase.PLANNING,
            screen_timestamp=100.0,
        )
        self.assertEqual(round_key, "3-2")

    def test_stage_recovery_does_not_retrigger_same_planning_round(self) -> None:
        previous_snapshot = UISnapshot(
            phase=GamePhase.SHOPPING,
            round_key="2-1:next",
            screen_timestamp=100.0,
        )
        round_key = _build_round_key(
            stage="2-2",
            timer=26,
            previous_snapshot=previous_snapshot,
            phase=GamePhase.POSITIONING,
            screen_timestamp=106.0,
        )
        self.assertEqual(round_key, "2-1:next")

    def test_planning_keeps_same_key_within_round(self) -> None:
        previous_snapshot = UISnapshot(
            phase=GamePhase.SHOPPING,
            round_key="planning:100",
            screen_timestamp=100.0,
        )
        round_key = _build_round_key(
            stage="",
            timer=21,
            previous_snapshot=previous_snapshot,
            phase=GamePhase.POSITIONING,
            screen_timestamp=104.0,
        )
        self.assertEqual(round_key, "planning:100")

    def test_new_planning_round_after_combat_advances_once(self) -> None:
        previous_snapshot = UISnapshot(
            phase=GamePhase.COMBAT,
            round_key="2-1",
            screen_timestamp=100.0,
        )
        round_key = _build_round_key(
            stage="",
            timer=29,
            previous_snapshot=previous_snapshot,
            phase=GamePhase.PLANNING,
            screen_timestamp=130.0,
        )
        self.assertEqual(round_key, "2-1:next")


if __name__ == "__main__":
    unittest.main()
