"""
Shared TFT Bot V5 data models.
"""

from dataclasses import dataclass, field
from enum import Enum


class GamePhase(Enum):
    IDLE = "idle"
    PLANNING = "planning"
    SHOPPING = "shopping"
    POSITIONING = "positioning"
    COMBAT = "combat"
    CAROUSEL = "carousel"


@dataclass(slots=True)
class BoardUnitVision:
    row: int
    col: int
    name: str | None = None
    star_level: int = 1
    confidence: float = 0.0


@dataclass(slots=True)
class ItemStack:
    slot_index: int
    name: str | None = None
    confidence: float = 0.0
    occupied: bool = False


@dataclass(slots=True)
class UISnapshot:
    phase: GamePhase = GamePhase.IDLE
    in_game: bool = False
    carousel_visible: bool = False
    stage: str = ""
    round_key: str = ""
    timer: int = -1
    gold: int = -1
    level: int = -1
    hp: int = -1
    shop: list[str | None] = field(default_factory=lambda: [None] * 5)
    shop_costs: list[int] = field(default_factory=lambda: [0] * 5)
    bench: list[str | None] = field(default_factory=lambda: [None] * 9)
    board_units: list[BoardUnitVision] = field(default_factory=list)
    board_occupancy: int = 0
    items: list[ItemStack] = field(default_factory=list)
    screen_timestamp: float = 0.0

    def is_planning(self) -> bool:
        return self.phase in {
            GamePhase.PLANNING,
            GamePhase.SHOPPING,
            GamePhase.POSITIONING,
        }


@dataclass(slots=True)
class EconomyPlan:
    strategy: str = "fast_8"
    hold_gold: int = 0
    next_interest_threshold: int = 0
    target_level: int = -1
    buy_xp_presses: int = 0
    reroll_budget: int = 0
    panic_mode: bool = False
    win_streak: int = 0
    loss_streak: int = 0
    notes: str = ""


@dataclass(slots=True)
class ItemRecommendation:
    slot_a: int
    slot_b: int
    result_item: str
    target_unit: str | None = None
    confidence: float = 0.0


@dataclass(slots=True)
class PositioningPlan:
    mode: str = "default"
    positions: dict[str, tuple[int, int]] = field(default_factory=dict)
    notes: str = ""


# Module public API
__all__ = [
    "GamePhase",
    "BoardUnitVision",
    "ItemStack",
    "UISnapshot",
    "EconomyPlan",
    "ItemRecommendation",
    "PositioningPlan",
]