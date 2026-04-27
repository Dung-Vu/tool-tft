import unittest

from bot_types import UISnapshot
from strategy import PositioningAI


class PositioningTests(unittest.TestCase):
    def test_anti_assassin_keeps_carry_in_backline_rows(self) -> None:
        ai = PositioningAI(
            {
                "carry": "KaiSa",
                "board_positions": {
                    "KaiSa": (3, 5),
                    "Kalista": (3, 1),
                    "Seraphine": (3, 3),
                    "Taric": (1, 2),
                },
                "positioning": {
                    "default_mode": "adaptive",
                    "anti_assassin": True,
                    "anti_shroud": False,
                },
            }
        )

        plan = ai.build_plan(UISnapshot(stage="4-2", board_occupancy=6))

        self.assertEqual(plan.mode, "anti_assassin")
        self.assertEqual(plan.positions["KaiSa"], (3, 3))
        self.assertEqual(plan.positions["Kalista"], (2, 2))
        self.assertEqual(plan.positions["Seraphine"], (2, 4))

    def test_build_plan_normalizes_carry_name_before_mode_adjustments(self) -> None:
        ai = PositioningAI(
            {
                "carry": "Kai'Sa",
                "board_positions": {
                    "KaiSa": (3, 6),
                    "Leona": (2, 3),
                },
                "positioning": {
                    "default_mode": "anti_shroud",
                },
            }
        )

        plan = ai.build_plan(UISnapshot())

        self.assertEqual(plan.positions["KaiSa"], (3, 5))


if __name__ == "__main__":
    unittest.main()
