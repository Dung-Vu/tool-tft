import time
import unittest
from pathlib import Path
from unittest.mock import patch

import cv2
import numpy as np

import vision_core
from bot_types import GamePhase, ShopSlotVision, UISnapshot
from vision_core import (
    FAST_TARGET_TEMPLATE_MAX_COUNT,
    _read_shop_with_ocr,
    capture_shop_snapshot,
    capture_ui_snapshot,
    get_shop_name_probe_region,
    get_shop_name_regions,
    read_shop,
    read_shop_details,
    reset_shop_ocr_state,
    save_calibration_preview_frame,
)


class VisionCaptureTests(unittest.TestCase):
    def setUp(self) -> None:
        reset_shop_ocr_state()

    def test_read_shop_with_ocr_batches_name_strip(self) -> None:
        screenshot = np.zeros((80, 360, 3), dtype=np.uint8)

        class FakeReader:
            def __init__(self) -> None:
                self.call_count = 0

            def readtext(self, _image, **_kwargs):
                self.call_count += 1
                return [
                    ([[20, 6], [55, 6], [55, 22], [20, 22]], "Aatrox", 0.91),
                    ([[146, 8], [194, 8], [194, 24], [146, 24]], "Caitlyn", 0.87),
                ]

        reader = FakeReader()

        with patch(
            "vision_core.get_shop_name_regions",
            return_value=[
                (10, 10, 60, 20),
                (80, 10, 60, 20),
                (150, 10, 60, 20),
                (220, 10, 60, 20),
                (290, 10, 60, 20),
            ],
        ), patch(
            "vision_core.get_shop_name_probe_region",
            return_value=(10, 10, 340, 20),
        ):
            results = _read_shop_with_ocr(
                screenshot,
                reader,
                buy_targets={"Aatrox", "Caitlyn"},
                allow_slot_fallback=False,
            )

        self.assertEqual(results, ["Aatrox", None, "Caitlyn", None, None])
        self.assertEqual(reader.call_count, 1)

    def test_read_shop_with_ocr_can_skip_slot_fallback(self) -> None:
        screenshot = np.zeros((80, 360, 3), dtype=np.uint8)

        class EmptyReader:
            def __init__(self) -> None:
                self.call_count = 0

            def readtext(self, _image, **_kwargs):
                self.call_count += 1
                return []

        reader = EmptyReader()

        with patch(
            "vision_core.get_shop_name_regions",
            return_value=[
                (10, 10, 60, 20),
                (80, 10, 60, 20),
                (150, 10, 60, 20),
                (220, 10, 60, 20),
                (290, 10, 60, 20),
            ],
        ):
            results = _read_shop_with_ocr(
                screenshot,
                reader,
                buy_targets={"Aatrox"},
                allow_slot_fallback=False,
            )

        self.assertEqual(results, [None, None, None, None, None])
        self.assertEqual(reader.call_count, 1)

    def test_read_shop_with_ocr_slot_fallback_runs_when_strip_misses(self) -> None:
        screenshot = np.zeros((80, 360, 3), dtype=np.uint8)

        class FallbackReader:
            def __init__(self) -> None:
                self.call_count = 0

            def readtext(self, _image, **_kwargs):
                self.call_count += 1
                if self.call_count == 2:
                    return [([[5, 5], [45, 5], [45, 18], [5, 18]], "Aatrox", 0.96)]
                return []

        reader = FallbackReader()

        with patch(
            "vision_core.get_shop_name_regions",
            return_value=[
                (10, 10, 60, 20),
                (80, 10, 60, 20),
                (150, 10, 60, 20),
                (220, 10, 60, 20),
                (290, 10, 60, 20),
            ],
        ), patch(
            "vision_core.brd.SHOP_SLOTS",
            [(40, 40), (110, 40), (180, 40), (250, 40), (320, 40)],
        ), patch("vision_core.detect_slot_cost", return_value=1):
            results = _read_shop_with_ocr(
                screenshot,
                reader,
                buy_targets={"Aatrox"},
                allow_slot_fallback=True,
            )

        self.assertEqual(results[0], "Aatrox")
        self.assertGreater(reader.call_count, 1)

    def test_read_shop_small_target_template_schedules_ocr_for_empty_slots(self) -> None:
        screenshot = np.zeros((220, 700, 3), dtype=np.uint8)
        template = np.zeros((120, 120, 3), dtype=np.uint8)
        cv2.rectangle(template, (10, 10), (109, 109), (255, 180, 40), -1)
        cv2.circle(template, (60, 60), 28, (40, 90, 220), -1)
        cv2.line(template, (15, 100), (100, 20), (0, 255, 0), 5)

        scaled_template = cv2.resize(template, (96, 96), interpolation=cv2.INTER_LINEAR)
        screenshot[52:148, 22:118] = scaled_template

        with patch(
            "vision_core.brd.SHOP_SLOTS",
            [(70, 100), (210, 100), (350, 100), (490, 100), (630, 100)],
        ), patch("vision_core._schedule_shop_ocr_scan") as mock_schedule_ocr:
            results = read_shop(
                screenshot,
                champion_templates={"TestChamp": template},
                use_ocr=True,
                ocr_reader=object(),
                buy_targets={"TestChamp"},
            )

        self.assertEqual(results[0], "TestChamp")
        mock_schedule_ocr.assert_called_once()

    def test_read_shop_fast_template_uses_first_eight_priority_targets(self) -> None:
        screenshot = np.zeros((220, 700, 3), dtype=np.uint8)
        templates = {
            f"Champ{idx}": np.full((32, 32, 3), idx + 1, dtype=np.uint8)
            for idx in range(9)
        }
        buy_priority = [f"Champ{idx}" for idx in range(9)]

        with patch(
            "vision_core._read_shop_with_target_template_details",
            return_value=[ShopSlotVision(slot=idx) for idx in range(5)],
        ) as mock_fast_scan, patch("vision_core._schedule_shop_ocr_scan"):
            read_shop_details(
                screenshot,
                templates,
                use_ocr=True,
                ocr_reader=object(),
                buy_targets=set(buy_priority),
                buy_priority=buy_priority,
            )

        selected_templates = mock_fast_scan.call_args.args[1]
        self.assertEqual(list(selected_templates), buy_priority[:FAST_TARGET_TEMPLATE_MAX_COUNT])

    def test_target_template_fast_path_does_not_run_cost_ocr(self) -> None:
        screenshot = np.zeros((220, 700, 3), dtype=np.uint8)
        template = np.zeros((32, 32, 3), dtype=np.uint8)

        with patch(
            "vision_core._rank_name_matches_in_crop",
            side_effect=[[("Aatrox", 0.50)]] + [[] for _idx in range(14)],
        ), patch("vision_core.detect_slot_cost") as mock_detect_cost:
            details = vision_core._read_shop_with_target_template_details(
                screenshot,
                {"Aatrox": template},
                signature="sig",
            )

        self.assertEqual(details[0].name, "Aatrox")
        self.assertEqual(details[0].cost, 0)
        mock_detect_cost.assert_not_called()

    def test_name_template_fast_path_detects_benchmark_aatrox_without_ocr(self) -> None:
        benchmark_frame = Path("debug_frames/shop_scan_benchmark/shop_000.png")
        if not benchmark_frame.exists():
            self.skipTest("benchmark shop frame is not available")

        screenshot = cv2.imread(str(benchmark_frame))
        frame_origin = (
            vision_core.brd.SHOP_SLOTS[0][0] - 90,
            vision_core.brd.SHOP_SLOTS[0][1] - 80,
        )
        templates = {
            name: vision_core._prepare_template_image(
                cv2.imread(f"assets/champions/{name}.png", cv2.IMREAD_UNCHANGED)
            )
            for name in ("Aatrox", "Caitlyn")
        }

        details = read_shop_details(
            screenshot,
            templates,
            frame_origin=frame_origin,
            use_ocr=False,
            buy_targets={"Aatrox", "Caitlyn"},
            buy_priority=["Aatrox", "Caitlyn"],
        )

        self.assertEqual([detail.name for detail in details], [None, None, None, "Aatrox", None])
        self.assertEqual(details[3].source, "name_template")

    def test_read_shop_uses_fresh_cached_ocr_without_resubmitting(self) -> None:
        screenshot = np.zeros((220, 700, 3), dtype=np.uint8)
        cached_details = [
            ShopSlotVision(slot=0, name="Aatrox", cost=1, source="ocr", confidence=0.9, signature="sig"),
            ShopSlotVision(slot=1),
            ShopSlotVision(slot=2),
            ShopSlotVision(slot=3),
            ShopSlotVision(slot=4),
        ]

        with patch(
            "vision_core._read_shop_with_target_template_details",
            return_value=[ShopSlotVision(slot=idx) for idx in range(5)],
        ), patch("vision_core._get_cached_shop_ocr_details", return_value=cached_details), patch(
            "vision_core._schedule_shop_ocr_scan"
        ) as mock_schedule_ocr:
            details = read_shop_details(
                screenshot,
                {},
                use_ocr=True,
                ocr_reader=object(),
                buy_targets={"Aatrox"},
                buy_priority=["Aatrox"],
            )

        self.assertEqual(details[0].name, "Aatrox")
        mock_schedule_ocr.assert_not_called()

    def test_read_shop_merges_cached_ocr_into_empty_template_slots(self) -> None:
        screenshot = np.zeros((220, 700, 3), dtype=np.uint8)
        template_details = [
            ShopSlotVision(slot=0, name="Aatrox", cost=1, source="target_template", confidence=0.8, signature="sig"),
            ShopSlotVision(slot=1, signature="sig"),
            ShopSlotVision(slot=2, signature="sig"),
            ShopSlotVision(slot=3, signature="sig"),
            ShopSlotVision(slot=4, signature="sig"),
        ]
        cached_details = [
            ShopSlotVision(slot=0, signature="sig"),
            ShopSlotVision(slot=1, signature="sig"),
            ShopSlotVision(slot=2, name="Caitlyn", cost=1, source="ocr", confidence=0.9, signature="sig"),
            ShopSlotVision(slot=3, signature="sig"),
            ShopSlotVision(slot=4, signature="sig"),
        ]

        with patch(
            "vision_core._read_shop_with_target_template_details",
            return_value=template_details,
        ), patch("vision_core._get_cached_shop_ocr_details", return_value=cached_details), patch(
            "vision_core._schedule_shop_ocr_scan"
        ) as mock_schedule_ocr:
            details = read_shop_details(
                screenshot,
                {},
                use_ocr=True,
                ocr_reader=object(),
                buy_targets={"Aatrox", "Caitlyn"},
                buy_priority=["Aatrox", "Caitlyn"],
            )

        self.assertEqual(details[0].name, "Aatrox")
        self.assertEqual(details[2].name, "Caitlyn")
        mock_schedule_ocr.assert_not_called()

    def test_read_shop_schedules_fast_strip_ocr_when_target_template_misses_all_slots(self) -> None:
        screenshot = np.zeros((220, 700, 3), dtype=np.uint8)

        with patch(
            "vision_core._read_shop_with_target_template_details",
            return_value=[ShopSlotVision(slot=idx, signature="sig") for idx in range(5)],
        ), patch("vision_core._read_shop_with_ocr_details") as mock_sync_ocr, patch(
            "vision_core._schedule_shop_ocr_scan"
        ) as mock_schedule_ocr:
            details = read_shop_details(
                screenshot,
                {},
                use_ocr=True,
                ocr_reader=object(),
                buy_targets={"Aatrox"},
                buy_priority=["Aatrox"],
                async_ocr=True,
            )

        self.assertFalse(any(detail.name for detail in details))
        mock_sync_ocr.assert_not_called()
        mock_schedule_ocr.assert_called_once()
        self.assertFalse(mock_schedule_ocr.call_args.args[4])

    def test_read_shop_runs_sync_ocr_when_async_disabled(self) -> None:
        screenshot = np.zeros((220, 700, 3), dtype=np.uint8)
        ocr_details = [
            ShopSlotVision(slot=0, signature="sig"),
            ShopSlotVision(slot=1, signature="sig"),
            ShopSlotVision(slot=2, signature="sig"),
            ShopSlotVision(slot=3, name="Aatrox", cost=1, source="ocr", confidence=0.96, signature="sig"),
            ShopSlotVision(slot=4, signature="sig"),
        ]

        with patch(
            "vision_core._read_shop_with_target_template_details",
            return_value=[ShopSlotVision(slot=idx, signature="sig") for idx in range(5)],
        ), patch("vision_core._read_shop_with_ocr_details", return_value=ocr_details) as mock_sync_ocr:
            details = read_shop_details(
                screenshot,
                {},
                use_ocr=True,
                ocr_reader=object(),
                buy_targets={"Aatrox"},
                buy_priority=["Aatrox"],
                async_ocr=False,
            )

        self.assertEqual(details[3].name, "Aatrox")
        mock_sync_ocr.assert_called_once()
        self.assertTrue(mock_sync_ocr.call_args.kwargs["allow_slot_fallback"])

    def test_read_shop_schedules_slot_fallback_when_cached_strip_ocr_misses_slots(self) -> None:
        screenshot = np.zeros((220, 700, 3), dtype=np.uint8)
        strip_details = [ShopSlotVision(slot=idx, signature="sig") for idx in range(5)]

        vision_core._set_cached_shop_ocr_details(
            vision_core._shop_ocr_key("sig", {"Aatrox"}, False),
            strip_details,
        )

        with patch("vision_core.compute_shop_signature", return_value="sig"), patch(
            "vision_core._read_shop_with_target_template_details",
            return_value=[ShopSlotVision(slot=idx, signature="sig") for idx in range(5)],
        ), patch("vision_core._schedule_shop_ocr_scan") as mock_schedule_ocr:
            details = read_shop_details(
                screenshot,
                {},
                use_ocr=True,
                ocr_reader=object(),
                buy_targets={"Aatrox"},
                buy_priority=["Aatrox"],
                async_ocr=True,
            )

        self.assertFalse(any(detail.name for detail in details))
        mock_schedule_ocr.assert_called_once()
        self.assertTrue(mock_schedule_ocr.call_args.args[4])

    def test_read_shop_reuses_cached_sync_strip_ocr_for_same_signature(self) -> None:
        screenshot = np.zeros((220, 700, 3), dtype=np.uint8)
        ocr_details = [
            ShopSlotVision(slot=0, name="Aatrox", cost=1, source="ocr", confidence=0.96, signature="sig"),
            ShopSlotVision(slot=1, signature="sig"),
            ShopSlotVision(slot=2, signature="sig"),
            ShopSlotVision(slot=3, signature="sig"),
            ShopSlotVision(slot=4, signature="sig"),
        ]

        with patch("vision_core.compute_shop_signature", return_value="sig"), patch(
            "vision_core._read_shop_with_target_template_details",
            return_value=[ShopSlotVision(slot=idx, signature="sig") for idx in range(5)],
        ), patch("vision_core._read_shop_with_ocr_details", return_value=ocr_details) as mock_sync_ocr, patch(
            "vision_core._schedule_shop_ocr_scan"
        ) as mock_schedule_ocr:
            vision_core._set_cached_shop_ocr_details(
                vision_core._shop_ocr_key("sig", {"Aatrox"}, False),
                ocr_details,
            )
            first_details = read_shop_details(
                screenshot,
                {},
                use_ocr=True,
                ocr_reader=object(),
                buy_targets={"Aatrox"},
                buy_priority=["Aatrox"],
                async_ocr=True,
            )
            second_details = read_shop_details(
                screenshot,
                {},
                use_ocr=True,
                ocr_reader=object(),
                buy_targets={"Aatrox"},
                buy_priority=["Aatrox"],
                async_ocr=True,
            )

        self.assertEqual(first_details[0].name, "Aatrox")
        self.assertEqual(second_details[0].name, "Aatrox")
        mock_sync_ocr.assert_not_called()
        self.assertTrue(mock_schedule_ocr.call_args.args[4])

    def test_cached_ocr_result_expires_and_signature_key_must_match(self) -> None:
        key = ("signature-a", ("Aatrox",), False)
        details = [ShopSlotVision(slot=idx, signature="signature-a") for idx in range(5)]
        details[0].name = "Aatrox"
        details[0].cost = 1
        details[0].source = "ocr"
        details[0].confidence = 0.9

        now = time.monotonic()
        vision_core._shop_ocr_cache[key] = (now, details)

        self.assertIsNotNone(vision_core._get_cached_shop_ocr_details(key, now))
        self.assertIsNone(vision_core._get_cached_shop_ocr_details(("signature-b", ("Aatrox",), False), now))
        self.assertIsNone(
            vision_core._get_cached_shop_ocr_details(
                key,
                now + vision_core.SHOP_SCAN_RESULT_TTL_SECONDS + 0.01,
            )
        )

    def test_capture_shop_snapshot_populates_only_shop_fields(self) -> None:
        screenshot = np.zeros((120, 120, 3), dtype=np.uint8)
        base_snapshot = UISnapshot(phase=GamePhase.PLANNING, in_game=True)

        with patch("vision_core.capture_core_snapshot", return_value=base_snapshot), patch(
            "vision_core.read_shop_details",
            return_value=[
                ShopSlotVision(slot=0, name="KaiSa", cost=3, source="target_template", confidence=0.8),
                ShopSlotVision(slot=1),
                ShopSlotVision(slot=2),
                ShopSlotVision(slot=3),
                ShopSlotVision(slot=4),
            ],
        ) as mock_read_shop_details, patch(
            "vision_core.read_bench"
        ) as mock_read_bench, patch("vision_core.detect_board_state") as mock_detect_board:
            snapshot = capture_shop_snapshot(screenshot, champion_templates={"KaiSa": np.zeros((8, 8, 3), dtype=np.uint8)})

        self.assertEqual(snapshot.phase, GamePhase.SHOPPING)
        self.assertEqual(snapshot.shop[0], "KaiSa")
        self.assertEqual(snapshot.shop_costs, [3, 0, 0, 0, 0])
        mock_read_shop_details.assert_called_once()
        mock_read_bench.assert_not_called()
        mock_detect_board.assert_not_called()

    def test_capture_ui_snapshot_detects_costs_only_for_populated_slots(self) -> None:
        screenshot = np.zeros((120, 120, 3), dtype=np.uint8)
        base_snapshot = UISnapshot(phase=GamePhase.PLANNING, in_game=True)

        with patch("vision_core.capture_core_snapshot", return_value=base_snapshot), patch(
            "vision_core.read_shop_details",
            return_value=[
                ShopSlotVision(slot=0, name="KaiSa", cost=1, source="template", confidence=0.8),
                ShopSlotVision(slot=1),
                ShopSlotVision(slot=2, name="Jax", cost=3, source="template", confidence=0.8),
                ShopSlotVision(slot=3),
                ShopSlotVision(slot=4),
            ],
        ):
            snapshot = capture_ui_snapshot(
                screenshot,
                champion_templates={},
                include_bench=False,
                include_board=False,
            )

        self.assertEqual(snapshot.shop_costs, [1, 0, 3, 0, 0])

    def test_capture_shop_snapshot_skips_gold_ocr_when_disabled(self) -> None:
        screenshot = np.zeros((120, 120, 3), dtype=np.uint8)
        base_snapshot = UISnapshot(phase=GamePhase.PLANNING, in_game=True)

        with patch("vision_core.capture_core_snapshot", return_value=base_snapshot), patch(
            "vision_core.read_shop_details",
            return_value=[ShopSlotVision(slot=idx) for idx in range(5)],
        ), patch("vision_core.read_gold") as mock_read_gold:
            capture_shop_snapshot(
                screenshot,
                champion_templates={},
                include_gold=False,
            )

        mock_read_gold.assert_not_called()

    def test_capture_shop_snapshot_uses_ocr_for_buy_targets_when_reader_available(self) -> None:
        screenshot = np.zeros((120, 120, 3), dtype=np.uint8)
        base_snapshot = UISnapshot(phase=GamePhase.PLANNING, in_game=True)

        with patch("vision_core.capture_core_snapshot", return_value=base_snapshot), patch(
            "vision_core.read_shop_details",
            return_value=[
                ShopSlotVision(slot=0, name="Aatrox", cost=1, source="target_template", confidence=0.8),
                ShopSlotVision(slot=1),
                ShopSlotVision(slot=2),
                ShopSlotVision(slot=3),
                ShopSlotVision(slot=4),
            ],
        ) as mock_read_shop_details:
            capture_shop_snapshot(
                screenshot,
                champion_templates={"Aatrox": np.zeros((8, 8, 3), dtype=np.uint8)},
                ocr_reader=object(),
                buy_targets={"Aatrox"},
                include_gold=False,
            )

        self.assertTrue(mock_read_shop_details.call_args.kwargs["use_ocr"])

    def test_capture_shop_snapshot_can_force_sync_ocr(self) -> None:
        screenshot = np.zeros((120, 120, 3), dtype=np.uint8)
        base_snapshot = UISnapshot(phase=GamePhase.PLANNING, in_game=True)

        with patch("vision_core.capture_core_snapshot", return_value=base_snapshot), patch(
            "vision_core.read_shop_details",
            return_value=[ShopSlotVision(slot=idx, signature="sig") for idx in range(5)],
        ) as mock_read_shop_details:
            capture_shop_snapshot(
                screenshot,
                champion_templates={},
                ocr_reader=object(),
                buy_targets={"Aatrox"},
                buy_priority=["Aatrox"],
                include_gold=False,
                async_ocr=False,
            )

        self.assertFalse(mock_read_shop_details.call_args.kwargs["async_ocr"])

    def test_capture_shop_snapshot_reuses_fresh_phase_without_phase_ocr(self) -> None:
        screenshot = np.zeros((120, 120, 3), dtype=np.uint8)
        previous_snapshot = UISnapshot(
            phase=GamePhase.PLANNING,
            in_game=True,
            stage="3-2",
            timer=25,
            screen_timestamp=time.time(),
        )

        with patch(
            "vision_core.read_shop_details",
            return_value=[ShopSlotVision(slot=idx) for idx in range(5)],
        ), patch("vision_core.read_stage") as mock_read_stage, patch(
            "vision_core.read_round_timer"
        ) as mock_read_timer:
            snapshot = capture_shop_snapshot(
                screenshot,
                champion_templates={},
                previous_snapshot=previous_snapshot,
                include_gold=False,
            )

        self.assertTrue(snapshot.in_game)
        self.assertEqual(snapshot.phase, GamePhase.PLANNING)
        mock_read_stage.assert_not_called()
        mock_read_timer.assert_not_called()

    def test_capture_core_snapshot_reuses_fresh_planning_phase_ocr_when_shop_visible(self) -> None:
        screenshot = np.zeros((120, 120, 3), dtype=np.uint8)
        previous_snapshot = UISnapshot(
            phase=GamePhase.PLANNING,
            in_game=True,
            stage="3-2",
            timer=24,
            screen_timestamp=time.time(),
        )

        with patch("vision_core._shop_visible", return_value=True), patch(
            "vision_core.get_foreground_window_title",
            return_value="League of Legends",
        ), patch("vision_core.read_stage") as mock_read_stage, patch(
            "vision_core.read_round_timer"
        ) as mock_read_timer:
            snapshot = vision_core.capture_core_snapshot(
                screenshot,
                previous_snapshot=previous_snapshot,
            )

        self.assertEqual(snapshot.stage, "3-2")
        self.assertEqual(snapshot.timer, 24)
        mock_read_stage.assert_not_called()
        mock_read_timer.assert_not_called()

    def test_save_calibration_preview_frame_works_without_item_bench_slots(self) -> None:
        screenshot = np.zeros((120, 120, 3), dtype=np.uint8)

        with patch("vision_core.os.makedirs"), patch("vision_core.cv2.imwrite", return_value=True) as mock_imwrite:
            path = save_calibration_preview_frame(screenshot, label="unit")

        self.assertIn("calibration_", path)
        mock_imwrite.assert_called_once()

    def test_get_shop_name_regions_prefers_explicit_config(self) -> None:
        with patch(
            "vision_core._load_shop_name_regions",
            return_value=[
                (10, 20, 30, 40),
                (50, 20, 30, 40),
                (90, 20, 30, 40),
                (130, 20, 30, 40),
                (170, 20, 30, 40),
            ],
        ):
            regions = get_shop_name_regions()

        self.assertEqual(regions[0], (10, 20, 30, 40))
        self.assertEqual(len(regions), 5)

    def test_get_shop_name_regions_caches_calibrated_config(self) -> None:
        with patch(
            "vision_core._load_shop_name_regions",
            return_value=[
                (10, 20, 30, 40),
                (50, 20, 30, 40),
                (90, 20, 30, 40),
                (130, 20, 30, 40),
                (170, 20, 30, 40),
            ],
        ) as mock_load_regions:
            first_regions = get_shop_name_regions()
            second_regions = get_shop_name_regions()

        self.assertEqual(first_regions, second_regions)
        mock_load_regions.assert_called_once()

    def test_get_shop_name_probe_region_wraps_all_name_regions(self) -> None:
        with patch(
            "vision_core._load_shop_name_regions",
            return_value=[
                (10, 20, 30, 10),
                (60, 22, 30, 10),
                (110, 24, 30, 10),
                (160, 26, 30, 10),
                (210, 28, 30, 10),
            ],
        ):
            probe = get_shop_name_probe_region(pad_x=5, pad_y=3)

        self.assertEqual(probe, (5, 17, 240, 24))

    def test_read_shop_auto_scales_template_to_fit_crop(self) -> None:
        screenshot = np.zeros((220, 700, 3), dtype=np.uint8)
        template = np.zeros((120, 120, 3), dtype=np.uint8)
        cv2.rectangle(template, (10, 10), (109, 109), (255, 180, 40), -1)
        cv2.circle(template, (60, 60), 28, (40, 90, 220), -1)
        cv2.line(template, (15, 100), (100, 20), (0, 255, 0), 5)

        scaled_template = cv2.resize(template, (96, 96), interpolation=cv2.INTER_LINEAR)
        screenshot[52:148, 22:118] = scaled_template

        with patch(
            "vision_core.brd.SHOP_SLOTS",
            [(70, 100), (210, 100), (350, 100), (490, 100), (630, 100)],
        ):
            results = read_shop(
                screenshot,
                champion_templates={"TestChamp": template},
                use_ocr=False,
                buy_targets={"TestChamp"},
            )

        self.assertEqual(results[0], "TestChamp")


if __name__ == "__main__":
    unittest.main()
