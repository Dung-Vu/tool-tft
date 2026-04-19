import unittest
from unittest.mock import patch

import input_handler


class InputDryRunTests(unittest.TestCase):
    def setUp(self) -> None:
        input_handler.set_dry_run(True, verbose=False)
        input_handler.clear_action_log()

    def tearDown(self) -> None:
        input_handler.set_dry_run(False)
        input_handler.clear_action_log()

    @patch.object(input_handler.keyboard, "is_pressed", return_value=False)
    def test_click_drag_and_key_are_logged_without_real_input(self, _mock_is_pressed) -> None:
        input_handler.click(100, 200)
        input_handler.drag(10, 20, 30, 40)
        input_handler.press_key("d")

        self.assertEqual(
            input_handler.get_action_log(),
            [
                "click (100, 200)",
                "drag (10, 20) -> (30, 40)",
                "press_key d",
            ],
        )


if __name__ == "__main__":
    unittest.main()
