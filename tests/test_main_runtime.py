import unittest
from unittest.mock import patch

import input_handler
import main
from bot_types import GamePhase, UISnapshot


class MainRuntimeTests(unittest.TestCase):
    def tearDown(self) -> None:
        input_handler.set_dry_run(False)
        input_handler.clear_action_log()

    def test_dry_run_cli_flag_enables_dry_run_input_mode(self) -> None:
        args = main.build_arg_parser().parse_args(["--dry-run"])

        main.apply_runtime_options(args)

        self.assertTrue(input_handler.is_dry_run())

    def test_default_cli_keeps_live_input_mode(self) -> None:
        input_handler.set_dry_run(True)
        args = main.build_arg_parser().parse_args([])

        main.apply_runtime_options(args)

        self.assertFalse(input_handler.is_dry_run())

    def test_default_shop_scan_uses_balanced_template_first_mode(self) -> None:
        args = main.build_arg_parser().parse_args([])

        self.assertFalse(args.shop_ocr_only)

    def test_shop_capture_region_origin_is_absolute(self) -> None:
        region, frame_origin = main.compute_shop_capture_region({"left": 100, "top": 200, "width": 1920, "height": 1080})

        self.assertEqual(region["left"], frame_origin[0])
        self.assertEqual(region["top"], frame_origin[1])
        self.assertGreater(region["left"], 100)
        self.assertGreater(region["top"], 200)

    def test_create_ocr_reader_handles_unavailable_easyocr(self) -> None:
        real_import = __import__

        def fake_import(name, *args, **kwargs):
            if name == "easyocr":
                raise ImportError("missing easyocr")
            return real_import(name, *args, **kwargs)

        with patch("builtins.__import__", side_effect=fake_import):
            self.assertIsNone(main.create_ocr_reader())

    def test_ocr_reader_provider_loads_reader_in_background(self) -> None:
        reader = object()
        calls = []

        def loader():
            calls.append("loaded")
            return reader

        provider = main.OCRReaderProvider(autostart=False, loader=loader)
        self.assertIsNone(provider.get())

        self.assertIs(provider.wait(timeout=1.0), reader)
        self.assertEqual(calls, ["loaded"])
        self.assertIs(provider.get(), reader)

    def test_ocr_reader_provider_skips_loader_when_disabled(self) -> None:
        calls = []
        provider = main.OCRReaderProvider(enabled=False, loader=lambda: calls.append("loaded"))

        self.assertIsNone(provider.get())
        self.assertFalse(provider.is_ready())
        self.assertEqual(calls, [])

    def test_ocr_reader_provider_reports_ready_reader(self) -> None:
        reader = object()
        provider = main.OCRReaderProvider(autostart=False, loader=lambda: reader)

        self.assertFalse(provider.is_ready())
        self.assertIsNone(provider.get())
        self.assertIs(provider.wait(timeout=1.0), reader)
        self.assertTrue(provider.is_ready())

    def test_realtime_shop_scheduler_is_independent_from_phase_poll_interval(self) -> None:
        snapshot = UISnapshot(
            phase=GamePhase.PLANNING,
            in_game=True,
            screen_timestamp=10.09,
        )

        self.assertFalse(main.should_poll_phase(current_time=10.10, last_phase_poll=10.00))
        self.assertTrue(main.should_run_realtime_shop_tick(10.10, 9.99, snapshot))

    def test_realtime_shop_scheduler_requires_fresh_planning_snapshot(self) -> None:
        stale_snapshot = UISnapshot(
            phase=GamePhase.PLANNING,
            in_game=True,
            screen_timestamp=8.0,
        )
        combat_snapshot = UISnapshot(
            phase=GamePhase.COMBAT,
            in_game=True,
            screen_timestamp=10.09,
        )

        self.assertFalse(main.should_run_realtime_shop_tick(10.10, 9.99, stale_snapshot))
        self.assertFalse(main.should_run_realtime_shop_tick(10.10, 9.99, combat_snapshot))


if __name__ == "__main__":
    unittest.main()
