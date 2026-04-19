"""
Runtime validation helpers for TFT bot startup checks.
"""

from __future__ import annotations

from typing import Iterable

import board as brd
import config
from item_data import ITEM_COMPONENTS


def _format_name_list(names: Iterable[str], limit: int = 8) -> str:
    ordered = sorted({name for name in names if name})
    if not ordered:
        return "none"
    if len(ordered) <= limit:
        return ", ".join(ordered)
    return ", ".join(ordered[:limit]) + f" ... (+{len(ordered) - limit} more)"


def build_runtime_warnings(
    comp_library: list[dict],
    champion_templates: dict[str, object],
    item_templates: dict[str, object],
) -> list[str]:
    warnings: list[str] = []
    comp_champions = sorted({champion for comp in comp_library for champion in comp.get("champions", [])})
    template_names = set(champion_templates)

    missing_templates = [champion for champion in comp_champions if champion not in template_names]
    if missing_templates:
        warnings.append(f"Missing champion templates for comp units: {_format_name_list(missing_templates)}")

    missing_costs = [champion for champion in comp_champions if config.get_champion_cost(champion) <= 0]
    if missing_costs:
        warnings.append(f"Missing champion costs for comp units: {_format_name_list(missing_costs)}")

    if len(item_templates) < len(ITEM_COMPONENTS):
        warnings.append(
            f"Item component coverage is incomplete: {len(item_templates)}/{len(ITEM_COMPONENTS)} loaded"
        )

    calibration_status = brd.get_calibration_status()
    if calibration_status["active"] and calibration_status["missing_core_keys"]:
        warnings.append(
            "Calibration is active but still using defaults for: "
            f"{', '.join(calibration_status['missing_core_keys'])}"
        )

    for region_name, region in (
        ("gold_region", brd.GOLD_REGION),
        ("level_region", brd.LEVEL_REGION),
        ("stage_region", brd.STAGE_REGION),
        ("round_timer_region", brd.ROUND_TIMER_REGION),
        ("carousel_center_region", brd.CAROUSEL_CENTER_REGION),
    ):
        if region[2] <= 0 or region[3] <= 0:
            warnings.append(f"Calibration region {region_name} has non-positive size: {region}")

    if brd.HP_REGION[2] <= 0 or brd.HP_REGION[3] <= 0:
        warnings.append(
            f"HP region is unusable ({brd.HP_REGION}); HP-based end-game detection will be unreliable"
        )

    return warnings


def build_monitor_warnings(monitor: dict[str, int]) -> list[str]:
    warnings: list[str] = []
    calibration_status = brd.get_calibration_status()
    calibration_resolution = calibration_status.get("resolution")
    monitor_resolution = (int(monitor.get("width", 0)), int(monitor.get("height", 0)))

    if calibration_resolution and monitor_resolution != calibration_resolution:
        warnings.append(
            f"Calibration resolution {calibration_resolution[0]}x{calibration_resolution[1]} "
            f"does not match captured monitor {monitor_resolution[0]}x{monitor_resolution[1]}"
        )

    return warnings
