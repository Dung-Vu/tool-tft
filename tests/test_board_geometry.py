import unittest

import board


class BoardGeometryTests(unittest.TestCase):
    def test_calibrated_bottom_right_resolves_expected_hex_size(self) -> None:
        geometry = board.derive_board_geometry(
            board_top_left=(444, 346),
            board_bottom_right=(1085, 530),
            hex_width=105,
            hex_height=95,
            scan_radius=0,
        )

        self.assertEqual(geometry["hex_width"], 99)
        self.assertEqual(geometry["hex_height"], 61)
        self.assertEqual(geometry["board_scan_radius"], 28)

    def test_row_three_col_six_reaches_calibrated_bottom_right(self) -> None:
        geometry = board.derive_board_geometry(
            board_top_left=(444, 346),
            board_bottom_right=(1085, 530),
            hex_width=105,
            hex_height=95,
            scan_radius=0,
        )

        row = 3
        col = 6
        x = geometry["board_top_left"][0] + (col * geometry["hex_width"]) + (geometry["hex_width"] // 2)
        y = geometry["board_top_left"][1] + (row * geometry["hex_height"])

        self.assertLessEqual(abs(x - 1085), 2)
        self.assertLessEqual(abs(y - 530), 2)


if __name__ == "__main__":
    unittest.main()
