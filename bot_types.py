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
class ShopSlotVision:
    slot: int
    name: str | None = None
    cost: int = 0
    source: str = ""
    confidence: float = 0.0
    margin: float = 0.0
    signature: str = ""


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
    shop_signature: str = ""
    shop: list[str | None] = field(default_factory=lambda: [None] * 5)
    shop_costs: list[int] = field(default_factory=lambda: [0] * 5)
    shop_details: list[ShopSlotVision] = field(default_factory=list)
    bench: list[str | None] = field(default_factory=lambda: [None] * 9)
    board_units: list[BoardUnitVision] = field(default_factory=list)
    board_occupancy: int = 0
    screen_timestamp: float = 0.0

    def is_planning(self) -> bool:
        return self.phase in {
            GamePhase.PLANNING,
            GamePhase.SHOPPING,
            GamePhase.POSITIONING,
        }


@dataclass(slots=True)
class PositioningPlan:
    mode: str = "default"
    positions: dict[str, tuple[int, int]] = field(default_factory=dict)
    notes: str = ""


__all__ = [
    "GamePhase",
    "BoardUnitVision",
    "ShopSlotVision",
    "UISnapshot",
    "PositioningPlan",
]
