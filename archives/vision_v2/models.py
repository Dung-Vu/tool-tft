"""
Vision V2 - Data Types & Dataclasses

Define tất cả data types cho vision pipeline.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum, auto
from typing import Optional


class GameState(Enum):
    """Game state enum cho state machine."""
    NONE = auto()
    QUEUE = auto()          # Waiting in lobby
    LOADING = auto()        # Game loading
    PLANNING = auto()       # Planning phase (can buy/position)
    COMBAT = auto()         # Combat phase (cannot interact)
    CAROUSEL = auto()       # Carousel round
    END_GAME = auto()       # Game over screen
    RECONNECT = auto()      # Reconnect prompt


class ActionType(Enum):
    """Action types cho strategy engine."""
    BUY = auto()
    SELL = auto()
    ROLL = auto()
    BUY_XP = auto()
    POSITION = auto()
    COMBINE_ITEM = auto()
    MOVE_ITEM = auto()
    PICK_CAROUSEL = auto()


@dataclass
class DetectionResult:
    """
    Base detection result với confidence scoring.
    
    Attributes:
        name: Detected name/text
        confidence: Confidence score 0.0 - 1.0
        bbox: Bounding box (x1, y1, x2, y2)
        metadata: Additional metadata
    """
    name: str
    confidence: float = 0.0
    bbox: tuple[int, int, int, int] = (0, 0, 0, 0)
    metadata: dict = field(default_factory=dict)
    
    @property
    def is_reliable(self) -> bool:
        """Check if detection is reliable (confidence > 0.85)."""
        return self.confidence > 0.85
    
    @property
    def width(self) -> int:
        """Get bounding box width."""
        return self.bbox[2] - self.bbox[0]
    
    @property
    def height(self) -> int:
        """Get bounding box height."""
        return self.bbox[3] - self.bbox[1]
    
    @property
    def center(self) -> tuple[int, int]:
        """Get center point of bounding box."""
        return (
            (self.bbox[0] + self.bbox[2]) // 2,
            (self.bbox[1] + self.bbox[3]) // 2,
        )


@dataclass
class ChampionDetection(DetectionResult):
    """Champion detection result."""
    cost: int = 0
    stars: int = 1
    items: list[str] = field(default_factory=list)
    
    @classmethod
    def from_detection(cls, detection: DetectionResult, cost: int = 0, stars: int = 1) -> ChampionDetection:
        """Create from base DetectionResult."""
        return cls(
            name=detection.name,
            confidence=detection.confidence,
            bbox=detection.bbox,
            metadata=detection.metadata,
            cost=cost,
            stars=stars,
        )


@dataclass
class ItemDetection(DetectionResult):
    """Item detection result."""
    components: list[str] = field(default_factory=list)
    is_complete: bool = False


@dataclass
class GoldDetection(DetectionResult):
    """Gold detection result."""
    gold: int = 0
    
    @classmethod
    def from_detection(cls, detection: DetectionResult, gold: int = 0) -> GoldDetection:
        """Create from base DetectionResult."""
        return cls(
            name=detection.name,
            confidence=detection.confidence,
            bbox=detection.bbox,
            metadata=detection.metadata,
            gold=gold,
        )


@dataclass
class StageDetection(DetectionResult):
    """Stage detection result (e.g., "2-1")."""
    stage: str = ""
    round: int = 0
    
    @classmethod
    def from_detection(cls, detection: DetectionResult, stage: str = "") -> StageDetection:
        """Create from base DetectionResult."""
        # Parse stage to get round number
        round_num = 0
        if stage:
            try:
                parts = stage.split("-")
                if len(parts) == 2:
                    round_num = int(parts[0]) * 10 + int(parts[1])
            except ValueError:
                pass
        
        return cls(
            name=detection.name,
            confidence=detection.confidence,
            bbox=detection.bbox,
            metadata=detection.metadata,
            stage=stage,
            round=round_num,
        )


@dataclass
class LevelDetection(DetectionResult):
    """Level detection result."""
    level: int = 0
    xp: int = 0
    
    @classmethod
    def from_detection(cls, detection: DetectionResult, level: int = 0, xp: int = 0) -> LevelDetection:
        """Create from base DetectionResult."""
        return cls(
            name=detection.name,
            confidence=detection.confidence,
            bbox=detection.bbox,
            metadata=detection.metadata,
            level=level,
            xp=xp,
        )


@dataclass
class HPDetection(DetectionResult):
    """HP detection result."""
    hp: int = 0
    is_alive: bool = True


@dataclass
class ShopSlot:
    """Shop slot detection."""
    index: int
    champion: Optional[ChampionDetection] = None
    is_locked: bool = False
    bbox: tuple[int, int, int, int] = (0, 0, 0, 0)
    
    @property
    def is_empty(self) -> bool:
        """Check if slot is empty."""
        return self.champion is None


@dataclass
class BenchSlot:
    """Bench slot detection."""
    index: int
    champion: Optional[ChampionDetection] = None
    bbox: tuple[int, int, int, int] = (0, 0, 0, 0)
    
    @property
    def is_empty(self) -> bool:
        """Check if slot is empty."""
        return self.champion is None


@dataclass
class ItemBenchSlot:
    """Item bench slot detection."""
    index: int
    item: Optional[ItemDetection] = None
    bbox: tuple[int, int, int, int] = (0, 0, 0, 0)
    
    @property
    def is_empty(self) -> bool:
        """Check if slot is empty."""
        return self.item is None


@dataclass
class UIRegions:
    """
    UI region coordinates.
    
    Auto-detected từ screenshot hoặc calibration.
    """
    # Shop regions
    shop_y: int = 0
    shop_slots: list[tuple[int, int, int, int]] = field(default_factory=list)
    reroll_button: tuple[int, int, int, int] = (0, 0, 0, 0)
    buy_xp_button: tuple[int, int, int, int] = (0, 0, 0, 0)
    lock_button: tuple[int, int, int, int] = (0, 0, 0, 0)
    
    # Info regions
    gold: tuple[int, int, int, int] = (0, 0, 0, 0)
    level: tuple[int, int, int, int] = (0, 0, 0, 0)
    stage: tuple[int, int, int, int] = (0, 0, 0, 0)
    timer: tuple[int, int, int, int] = (0, 0, 0, 0)
    hp: tuple[int, int, int, int] = (0, 0, 0, 0)
    
    # Board regions
    board_top: tuple[int, int] = (0, 0)
    board_hex_size: tuple[int, int] = (0, 0)
    
    # Bench regions
    bench_slots: list[tuple[int, int, int, int]] = field(default_factory=list)
    item_bench_slots: list[tuple[int, int, int, int]] = field(default_factory=list)
    
    # Carousel
    carousel_center: tuple[int, int] = (0, 0)
    
    @property
    def shop_count(self) -> int:
        """Get number of shop slots."""
        return len(self.shop_slots)
    
    @property
    def bench_count(self) -> int:
        """Get number of bench slots."""
        return len(self.bench_slots)
    
    @property
    def item_bench_count(self) -> int:
        """Get number of item bench slots."""
        return len(self.item_bench_slots)


@dataclass
class UISnapshot:
    """
    Full UI snapshot từ vision pipeline.
    
    Combine tất cả detections từ một screenshot.
    """
    timestamp: float
    screenshot_path: Optional[str] = None
    
    # Game state
    game_state: GameState = GameState.NONE
    phase: str = ""  # planning, combat, carousel
    
    # UI info
    gold: int = 0
    level: int = 0
    xp: int = 0
    stage: str = ""
    hp: int = 100
    timer_visible: bool = False
    
    # Shop
    shop_slots: list[ShopSlot] = field(default_factory=list)
    shop_visible: bool = False
    shop_locked: bool = False
    
    # Bench
    bench_slots: list[BenchSlot] = field(default_factory=list)
    item_bench_slots: list[ItemBenchSlot] = field(default_factory=list)
    
    # Regions
    regions: Optional[UIRegions] = None
    
    # Raw detections
    gold_detection: Optional[GoldDetection] = None
    stage_detection: Optional[StageDetection] = None
    level_detection: Optional[LevelDetection] = None
    hp_detection: Optional[HPDetection] = None
    
    @property
    def round_number(self) -> int:
        """Get round number from stage (e.g., 2-1 → 21)."""
        if not self.stage:
            return 0
        try:
            parts = self.stage.split("-")
            if len(parts) == 2:
                return int(parts[0]) * 10 + int(parts[1])
        except ValueError:
            pass
        return 0
    
    @property
    def stage_major(self) -> int:
        """Get major stage number (e.g., 2-1 → 2)."""
        if not self.stage:
            return 0
        try:
            return int(self.stage.split("-")[0])
        except (ValueError, IndexError):
            return 0
    
    def get_champions_on_bench(self) -> list[ChampionDetection]:
        """Get all champions on bench."""
        return [
            slot.champion
            for slot in self.bench_slots
            if slot.champion is not None
        ]
    
    def get_champions_in_shop(self) -> list[ChampionDetection]:
        """Get all champions in shop."""
        return [
            slot.champion
            for slot in self.shop_slots
            if slot.champion is not None
        ]
    
    def get_items_on_bench(self) -> list[ItemDetection]:
        """Get all items on item bench."""
        return [
            slot.item
            for slot in self.item_bench_slots
            if slot.item is not None
        ]


# Action Classes

@dataclass
class ActionPlan:
    """
    Action plan từ strategy engine.
    
    List of actions to execute trong planning phase.
    """
    actions: list[Action] = field(default_factory=list)
    notes: str = ""
    priority: str = "normal"  # normal, high, urgent
    
    def add(self, action: Action) -> None:
        """Add action to plan."""
        self.actions.append(action)
    
    def is_empty(self) -> bool:
        """Check if plan is empty."""
        return len(self.actions) == 0


@dataclass
class Action:
    """Base action class."""
    type: ActionType
    priority: int = 0  # Higher = more important
    metadata: dict = field(default_factory=dict)


@dataclass
class BuyAction(Action):
    """Buy champion action."""
    champion_name: str = ""
    slot_index: int = -1
    cost: int = 0
    
    def __post_init__(self):
        self.type = ActionType.BUY


@dataclass
class SellAction(Action):
    """Sell champion action."""
    champion_name: str = ""
    bench_index: int = -1
    
    def __post_init__(self):
        self.type = ActionType.SELL


@dataclass
class RollAction(Action):
    """Reroll shop action."""
    gold_to_spend: int = 0
    
    def __post_init__(self):
        self.type = ActionType.ROLL


@dataclass
class BuyXPAction(Action):
    """Buy XP action."""
    amount: int = 4  # 4 XP per purchase
    
    def __post_init__(self):
        self.type = ActionType.BUY_XP


@dataclass
class PositionAction(Action):
    """Position champion action."""
    champion_name: str = ""
    from_pos: tuple[int, int] = (0, 0)
    to_pos: tuple[int, int] = (0, 0)
    mode: str = "default"  # default, anti_assassin, anti_shroud, spread
    
    def __post_init__(self):
        self.type = ActionType.POSITION


@dataclass
class CombineItemAction(Action):
    """Combine item action."""
    item_name: str = ""
    component1: str = ""
    component2: str = ""
    slot1: int = -1
    slot2: int = -1
    
    def __post_init__(self):
        self.type = ActionType.COMBINE_ITEM


@dataclass
class MoveItemAction(Action):
    """Move item action."""
    item_name: str = ""
    from_slot: int = -1
    to_champion: str = ""
    
    def __post_init__(self):
        self.type = ActionType.MOVE_ITEM


@dataclass
class PickCarouselAction(Action):
    """Pick carousel item action."""
    champion_name: str = ""
    item_name: str = ""
    position: tuple[int, int] = (0, 0)
    
    def __post_init__(self):
        self.type = ActionType.PICK_CAROUSEL


# Type aliases
BoardPosition = tuple[int, int]  # (row, col)
Color = tuple[int, int, int]  # (R, G, B)
BoundingBox = tuple[int, int, int, int]  # (x1, y1, x2, y2)
