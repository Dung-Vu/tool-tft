"""
TFT Bot - Data Fusion Layer

Kết hợp data từ LCU API và Vision Engine, ưu tiên LCU khi available.
Architecture: LCU connected + valid data -> ưu tiên LCU
              LCU disconnected -> fallback vision
"""

import logging
from typing import Optional, List, Dict, Any

from lcu_connector import LCUConnector

logger = logging.getLogger(__name__)


class DataFusionEngine:
    """Engine to fuse LCU and Vision data with priority matrix.

    Priority Matrix:
    - Gold, HP, Level: LCU > Vision (LCU exact, Vision OCR error-prone)
    - Shop Champions: Vision > LCU (better matching in-game)
    - Shop Costs: LCU > Vision (exact from API)
    - Board State: Vision only (LCU doesn't provide)
    - Items: Vision only (LCU doesn't provide)
    """

    def __init__(self, lcu: LCUConnector, vision_engine: Optional[Any] = None):
        """Initialize fusion engine.

        Args:
            lcu: LCUConnector instance (singleton)
            vision_engine: VisionEngine instance (optional, for fallback)
        """
        self.lcu = lcu
        self.vision = vision_engine

        # Cache cho vision data (dùng khi LCU disconnect)
        self._cached_gold: int = 0
        self._cached_hp: int = 100
        self._cached_level: int = 1
        self._cached_shop: List[str] = []
        self._cached_shop_costs: List[int] = []

        # Flag để toggle LCU usage (F4 hotkey)
        self.use_lcu: bool = True

    def set_vision_engine(self, vision: Any) -> None:
        """Set vision engine for fallback."""
        self.vision = vision

    def update_from_snapshot(self, snapshot: Any) -> None:
        """Refresh fallback caches from the latest UI snapshot."""
        if snapshot is None:
            return

        gold = getattr(snapshot, 'gold', -1)
        hp = getattr(snapshot, 'hp', -1)
        level = getattr(snapshot, 'level', -1)
        shop = getattr(snapshot, 'shop', None)
        shop_costs = getattr(snapshot, 'shop_costs', None)

        if gold >= 0:
            self._cached_gold = int(gold)
        if hp >= 0:
            self._cached_hp = int(hp)
        if level > 0:
            self._cached_level = int(level)
        if shop:
            self._cached_shop = list(shop)
        if shop_costs:
            self._cached_shop_costs = list(shop_costs)

    def toggle_lcu(self) -> bool:
        """Toggle LCU usage on/off.

        Returns:
            New state of use_lcu flag.
        """
        self.use_lcu = not self.use_lcu
        logger.info(f"LCU usage {'enabled' if self.use_lcu else 'disabled'}")
        return self.use_lcu

    def _should_use_lcu(self) -> bool:
        """Check if LCU should be used for data.

        Returns:
            True if LCU connected, in_game()=False, and use_lcu=True
        """
        if not self.use_lcu:
            return False
        if not self.lcu or not self.lcu.connected:
            return False
        if self.lcu.in_game():
            logger.debug("LCU in_game=True, falling back to vision")
            return False
        return True

    # === Economy Data (LCU Priority) ===

    def get_gold(self) -> int:
        """Get current gold.

        Priority: LCU > Vision > Cached
        """
        if self._should_use_lcu():
            tft_stats = self.lcu.get_tft_stats()
            if tft_stats and 'gold' in tft_stats:
                gold = int(tft_stats['gold'])
                self._cached_gold = gold
                logger.debug(f"Gold (LCU): {gold}")
                return gold

        # Fallback: return cached value from last snapshot update
        logger.debug(f"Gold (Cached): {self._cached_gold}")
        return self._cached_gold

    def get_hp(self) -> int:
        """Get current HP.

        Priority: LCU > Vision > Cached
        """
        if self._should_use_lcu():
            tft_stats = self.lcu.get_tft_stats()
            if tft_stats and 'health' in tft_stats:
                hp = int(tft_stats['health'])
                self._cached_hp = hp
                logger.debug(f"HP (LCU): {hp}")
                return hp

        # Fallback: return cached value from last snapshot update
        logger.debug(f"HP (Cached): {self._cached_hp}")
        return self._cached_hp

    def get_level(self) -> int:
        """Get current level.

        Priority: LCU > Vision > Cached
        """
        if self._should_use_lcu():
            tft_stats = self.lcu.get_tft_stats()
            if tft_stats and 'level' in tft_stats:
                level = int(tft_stats['level'])
                self._cached_level = level
                logger.debug(f"Level (LCU): {level}")
                return level

        # Fallback: return cached value from last snapshot update
        logger.debug(f"Level (Cached): {self._cached_level}")
        return self._cached_level

    # === Shop Data ===

    def get_shop(self) -> List[str]:
        """Get current shop champions.

        Priority: Vision (in-game) > LCU (lobby) > Cached
        Vision preferred because LCU shop data limited in-game.
        """
        # Always prefer live vision adapter for shop when available.
        if self.vision and hasattr(self.vision, 'get_shop'):
            shop = self.vision.get_shop()
            if shop:
                self._cached_shop = shop
                logger.debug(f"Shop (Vision): {shop}")
                return shop

        # Fallback LCU (only works in champ select)
        if self.lcu.connected:
            shop_data = self.lcu.get_tft_shop_data()
            if shop_data and shop_data.get('myTeam'):
                # Convert champ IDs to names (requires mapping)
                shop = [str(champ.get('championId', '')) for champ in shop_data['myTeam']]
                self._cached_shop = shop
                logger.debug(f"Shop (LCU): {shop}")
                return shop

        logger.debug(f"Shop (Cached): {self._cached_shop}")
        return self._cached_shop

    def get_shop_costs(self) -> List[int]:
        """Get shop champion costs.

        Priority: LCU (exact) > Vision (color guess) > Cached
        """
        # LCU provides exact costs in champ select
        if self._should_use_lcu():
            shop_data = self.lcu.get_tft_shop_data()
            if shop_data and shop_data.get('session'):
                # Extract costs from LCU session data
                # Note: Actual structure depends on Riot API
                costs = []
                for champ in shop_data.get('myTeam', []):
                    cost = champ.get('cost', 0)
                    if cost > 0:
                        costs.append(cost)
                if costs:
                    self._cached_shop_costs = costs
                    logger.debug(f"Shop costs (LCU): {costs}")
                    return costs

        # Fallback: return cached value from last snapshot update
        logger.debug(f"Shop costs (Cached): {self._cached_shop_costs}")
        return self._cached_shop_costs

    # === Board State (Vision Only) ===

    def get_board_state(self) -> Optional[List[Dict]]:
        """Get current board state (champions on board).

        Vision only - LCU doesn't provide board state.
        """
        if self.vision and hasattr(self.vision, 'get_board_state'):
            return self.vision.get_board_state()
        return None

    def get_items(self) -> Optional[List[Dict]]:
        """Get items on bench/board.

        Vision only - LCU doesn't provide item data.
        """
        if self.vision and hasattr(self.vision, 'get_items'):
            return self.vision.get_items()
        return None

    # === Combined State ===

    def get_full_state(self) -> Dict[str, Any]:
        """Get complete game state from fused sources.

        Returns:
            Dict with all game state fields.
        """
        return {
            'gold': self.get_gold(),
            'hp': self.get_hp(),
            'level': self.get_level(),
            'shop': self.get_shop(),
            'shop_costs': self.get_shop_costs(),
            'board_state': self.get_board_state(),
            'items': self.get_items(),
            'source': self.get_data_source(),
        }

    def get_data_source(self) -> str:
        """Get current data source.

        Returns:
            'l' for LCU, 'v' for Vision, 'c' for Cached
        """
        if self._should_use_lcu():
            return 'l'
        if self.vision:
            return 'v'
        return 'c'


# Module public API
__all__ = [
    "DataFusionEngine",
]
