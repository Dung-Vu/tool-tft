"""
TFT Bot Vision - Region Definitions

Functions for getting MSS-compatible region dicts for UI elements.
"""

from __future__ import annotations

import board as brd


def get_shop_region() -> dict:
    """Get MSS-compatible region dict for JUST the shop area."""
    first_slot = brd.SHOP_SLOTS[0]
    last_slot = brd.SHOP_SLOTS[4]
    return {
        "top": first_slot[1] - 80,
        "left": first_slot[0] - 90,
        "width": (last_slot[0] - first_slot[0]) + 180,
        "height": 160,
    }


def get_bench_region() -> dict:
    """Get MSS-compatible region dict for JUST the bench area."""
    first_bench = brd.BENCH_SLOTS[0]
    last_bench = brd.BENCH_SLOTS[8]
    return {
        "top": first_bench[1] - 60,
        "left": first_bench[0] - 60,
        "width": (last_bench[0] - first_bench[0]) + 120,
        "height": 120,
    }


def get_item_bench_region() -> dict:
    """Get MSS-compatible region dict for the item bench area."""
    first_slot = brd.ITEM_BENCH_SLOTS[0]
    last_slot = brd.ITEM_BENCH_SLOTS[-1]
    return {
        "top": first_slot[1] - 35,
        "left": first_slot[0] - 35,
        "width": (last_slot[0] - first_slot[0]) + 70,
        "height": 70,
    }


# Module public API
__all__ = [
    "get_shop_region",
    "get_bench_region",
    "get_item_bench_region",
]