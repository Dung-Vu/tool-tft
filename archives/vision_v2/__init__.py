"""
Vision V2 - Computer Vision Module cho TFT Bot V5

OCR-first approach, hỗ trợ đa ngôn ngữ, confidence scoring.
"""

from vision_v2.models import (
    DetectionResult,
    ChampionDetection,
    ItemDetection,
    GoldDetection,
    StageDetection,
    LevelDetection,
    HPDetection,
    UISnapshot,
    UIRegions,
    GameState,
    ActionPlan,
    BuyAction,
    SellAction,
    RollAction,
    BuyXPAction,
    PositionAction,
    CombineItemAction,
    ShopSlot,
    BenchSlot,
    ItemBenchSlot,
)

from vision_v2.capture import (
    capture_screen,
    capture_region,
    ScreenshotCapture,
)

from vision_v2.ocr import (
    OCREngine,
    ocr_text,
    ocr_champion_name,
    ocr_gold,
    ocr_stage,
    ocr_level,
)

from vision_v2.template import (
    TemplateMatcher,
    match_template,
    match_champion,
)

from vision_v2.color import (
    detect_cost_color,
    detect_border_color,
    ColorDetector,
)

from vision_v2.regions import (
    detect_ui_regions,
    detect_shop_slots,
    detect_gold_box,
    detect_stage_text,
    auto_calibrate_regions,
)

from vision_v2.state_machine import (
    StateMachine,
    PhaseDetector,
    EdgeCaseHandler,
    GamePhase,
    detect_phase,
    update_game_state,
    get_state_machine,
)

from vision_v2.debug import (
    DebugOverlay,
    save_debug_screenshot,
    visualize_detection,
    compare_images,
)

from vision_v2.strategy import (
    SimpleStrategy,
    ItemManager,
    EconomyConfig,
    LevelTargets,
    get_strategy,
    make_decision,
)

__version__ = "2.0.0"
__all__ = [
    # Types
    "DetectionResult",
    "ChampionDetection",
    "ItemDetection",
    "GoldDetection",
    "StageDetection",
    "LevelDetection",
    "HPDetection",
    "UISnapshot",
    "UIRegions",
    "GameState",
    "ActionPlan",
    "BuyAction",
    "SellAction",
    "RollAction",
    "BuyXPAction",
    "PositionAction",
    "CombineItemAction",
    # Capture
    "capture_screen",
    "capture_region",
    "ScreenshotCapture",
    # OCR
    "OCREngine",
    "ocr_text",
    "ocr_champion_name",
    "ocr_gold",
    "ocr_stage",
    "ocr_level",
    # Template
    "TemplateMatcher",
    "match_template",
    "match_champion",
    # Color
    "detect_cost_color",
    "detect_border_color",
    "ColorDetector",
    # Regions
    "detect_ui_regions",
    "detect_shop_slots",
    "detect_gold_box",
    "detect_stage_text",
    "auto_calibrate_regions",
    # State Machine
    "StateMachine",
    "PhaseDetector",
    "EdgeCaseHandler",
    "GamePhase",
    "detect_phase",
    "update_game_state",
    "get_state_machine",
    # Debug
    "DebugOverlay",
    "save_debug_screenshot",
    "visualize_detection",
    "compare_images",
    # Strategy
    "SimpleStrategy",
    "ItemManager",
    "EconomyConfig",
    "LevelTargets",
    "get_strategy",
    "make_decision",
]
