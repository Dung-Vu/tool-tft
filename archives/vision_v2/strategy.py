"""
Strategy Engine V2 - Simple & Reliable

Decision-making engine cho TFT bot.
Focus: Buy champions, roll, level, position based on template matching.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

try:
    import structlog
    log = structlog.get_logger()
except ImportError:
    log = None  # type: ignore

from vision_v2.models import (
    UISnapshot,
    ShopSlot,
    ChampionDetection,
    ActionPlan,
    BuyAction,
    RollAction,
    BuyXPAction,
    PositionAction,
)

from vision_v2.state_machine import GameState, GamePhase


def _log_info(msg: str, **kwargs) -> None:
    if log:
        log.info(msg, **kwargs)

def _log_warning(msg: str, **kwargs) -> None:
    if log:
        log.warning(msg, **kwargs)


@dataclass
class EconomyConfig:
    """Economy configuration."""
    interest_floor: int = 50      # Gold threshold for interest
    roll_threshold: int = 50      # Roll when gold >= this
    panic_hp: int = 30            # Panic mode when HP < this
    panic_roll_gold: int = 20     # Roll to this gold in panic mode
    slow_roll_level: int = 7      # Level for slow rolling


@dataclass
class LevelTargets:
    """Level targets by stage."""
    stage_2: int = 4
    stage_3: int = 6
    stage_4: int = 8
    stage_5: int = 9
    
    def get_target(self, stage: str) -> int:
        """Get target level for stage."""
        if not stage:
            return 4
        
        try:
            major = int(stage.split("-")[0])
            attr = f"stage_{major}"
            return getattr(self, attr, 4)
        except (ValueError, AttributeError):
            return 4


class SimpleStrategy:
    """
    Simple strategy engine.
    
    Decisions:
    1. Buy champions in comp
    2. Roll when at interest cap
    3. Buy XP when ahead
    4. Position units
    
    Usage:
        strategy = SimpleStrategy(comp_config)
        plan = strategy.decide(snapshot)
    """
    
    def __init__(
        self,
        comp_config: dict,
        economy_config: Optional[EconomyConfig] = None,
        level_targets: Optional[LevelTargets] = None,
    ):
        """
        Initialize strategy.
        
        Args:
            comp_config: Comp config from config.py
            economy_config: Economy settings
            level_targets: Level targets by stage
        """
        self.comp_config = comp_config
        self.economy_config = economy_config or EconomyConfig()
        self.level_targets = level_targets or LevelTargets()
        
        # Extract comp info
        self.target_champions = set(comp_config.get("champions", []))
        self.carry = comp_config.get("carry", "")
        self.board_positions = comp_config.get("board_positions", {})
        
        _log_info(
            "strategy_initialized",
            comp_name=comp_config.get("name", "Unknown"),
            target_count=len(self.target_champions),
        )
    
    def decide(self, snapshot: UISnapshot) -> ActionPlan:
        """
        Make decisions based on snapshot.
        
        Args:
            snapshot: Current UI snapshot
        
        Returns:
            ActionPlan with actions to execute
        """
        actions = []
        notes = []
        
        # Check game state
        if snapshot.gold == 0:
            # Vision failed, skip this round
            _log_warning("snapshot_invalid", reason="gold_not_detected")
            return ActionPlan(actions=[], notes=["Vision failed"])
        
        # 1. Buy champions in comp
        buy_actions = self._decide_buy(snapshot)
        actions.extend(buy_actions)
        
        # 2. Roll if at interest cap
        if self._should_roll(snapshot):
            actions.append(RollAction(gold_to_spend=2))
            notes.append(f"Rolling (gold={snapshot.gold})")
        
        # 3. Buy XP if ahead
        if self._should_buy_xp(snapshot):
            actions.append(BuyXPAction())
            notes.append(f"Buying XP (gold={snapshot.gold}, level={snapshot.level})")
        
        # 4. Position units (only in planning phase)
        if snapshot.shop_visible and not snapshot.gold == 0:
            position_actions = self._decide_position(snapshot)
            actions.extend(position_actions)
        
        # Priority based on HP
        priority = "normal"
        if snapshot.hp < self.economy_config.panic_hp:
            priority = "urgent"
            notes.append(f"PANIC MODE (HP={snapshot.hp})")
        
        return ActionPlan(
            actions=actions,
            notes="; ".join(notes),
            priority=priority,
        )
    
    def _decide_buy(self, snapshot: UISnapshot) -> list[BuyAction]:
        """
        Decide which champions to buy.
        
        Args:
            snapshot: UI snapshot
        
        Returns:
            List of BuyAction
        """
        actions = []
        gold = snapshot.gold
        
        for slot in snapshot.shop_slots:
            if slot.champion is None:
                continue
            
            champion = slot.champion
            
            # Check if champion in comp
            if champion.name not in self.target_champions:
                continue
            
            # Check if can afford
            if gold < champion.cost:
                continue
            
            # Buy it
            actions.append(BuyAction(
                champion_name=champion.name,
                slot_index=slot.index,
                cost=champion.cost,
            ))
            
            gold -= champion.cost
            _log_info("buy_decision", champion=champion.name, cost=champion.cost)
        
        return actions
    
    def _should_roll(self, snapshot: UISnapshot) -> bool:
        """
        Decide if should roll.
        
        Rules:
        - Roll when gold >= roll_threshold
        - Panic roll when HP < panic_hp
        """
        gold = snapshot.gold
        hp = snapshot.hp
        
        # Panic roll
        if hp < self.economy_config.panic_hp:
            if gold > self.economy_config.panic_roll_gold:
                return True
        
        # Normal roll at interest cap
        if gold >= self.economy_config.roll_threshold:
            return True
        
        return False
    
    def _should_buy_xp(self, snapshot: UISnapshot) -> bool:
        """
        Decide if should buy XP.
        
        Rules:
        - Buy XP when gold > 50 (interest secured)
        - Buy XP when level < target for stage
        """
        gold = snapshot.gold
        level = snapshot.level
        stage = snapshot.stage
        
        # Need gold for interest
        if gold <= 50:
            return False
        
        # Check if behind on level
        target_level = self.level_targets.get_target(stage)
        if level < target_level:
            return True
        
        return False
    
    def _decide_position(self, snapshot: UISnapshot) -> list[PositionAction]:
        """
        Decide positioning adjustments.
        
        For now, simple implementation.
        Will be expanded later.
        """
        # TODO: Implement positioning logic
        return []


@dataclass
class ItemRecommendation:
    """Item recommendation for carry."""
    item_name: str
    components: list[str]
    priority: int  # 1 = highest


class ItemManager:
    """
    Manage item decisions.
    
    - Recommend items for carries
    - Decide which items to combine
    - Decide which champions to itemize
    """
    
    # Item priorities for common carries
    CARRY_ITEMS = {
        "KaiSa": ["NashorsTooth", "GuinsoosRageblade", "ProtectorVow"],
        "Jinx": ["GiantSlayer", "InfinityEdge", "LastWhisper"],
        "Graves": ["InfinityEdge", "Bloodthirster", "GiantSlayer"],
    }
    
    def __init__(self):
        """Initialize item manager."""
        self.recommendations: list[ItemRecommendation] = []
    
    def recommend_for_carry(self, carry_name: str) -> list[ItemRecommendation]:
        """
        Get item recommendations for carry.
        
        Args:
            carry_name: Champion name
        
        Returns:
            List of item recommendations
        """
        items = self.CARRY_ITEMS.get(carry_name, [])
        
        recommendations = []
        for priority, item_name in enumerate(items, 1):
            # TODO: Get components from item_data.py
            recommendations.append(ItemRecommendation(
                item_name=item_name,
                components=[],  # Will be populated from item_data
                priority=priority,
            ))
        
        return recommendations
    
    def should_combine_item(
        self,
        item_name: str,
        available_components: list[str],
        carry_has_items: bool,
    ) -> bool:
        """
        Decide if should combine item.
        
        Args:
            item_name: Item to combine
            available_components: Components on bench
            carry_has_items: Whether carry already has items
        
        Returns:
            True if should combine
        """
        # Don't combine if carry already has 3 items
        if carry_has_items:
            return False
        
        # Combine if we have components for priority item
        # TODO: Check component requirements
        
        return True


# Convenience functions

_default_strategy: Optional[SimpleStrategy] = None


def get_strategy(comp_config: dict) -> SimpleStrategy:
    """Get or create strategy instance."""
    global _default_strategy
    if _default_strategy is None or _default_strategy.comp_config != comp_config:
        _default_strategy = SimpleStrategy(comp_config)
    return _default_strategy


def make_decision(
    snapshot: UISnapshot,
    comp_config: dict,
) -> ActionPlan:
    """
    Make decision for current state.
    
    Convenience function for quick decisions.
    
    Args:
        snapshot: UI snapshot
        comp_config: Comp config
    
    Returns:
        ActionPlan
    """
    strategy = get_strategy(comp_config)
    return strategy.decide(snapshot)


if __name__ == "__main__":
    # Test strategy engine
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).parent.parent))
    
    from vision_v2.models import UISnapshot, ShopSlot, ChampionDetection

    print("Testing Strategy Engine:")

    # Create mock snapshot
    snapshot = UISnapshot(
        timestamp=0.0,
        gold=55,
        level=5,
        stage="3-2",
        hp=45,
        shop_slots=[
            ShopSlot(
                index=0,
                champion=ChampionDetection(name="KaiSa", cost=3, confidence=0.95),
            ),
            ShopSlot(
                index=1,
                champion=ChampionDetection(name="Aatrox", cost=1, confidence=0.90),
            ),
        ],
    )

    # Test comp config
    comp_config = {
        "name": "KaiSa Fast 8",
        "champions": ["KaiSa", "ChoGath", "MissFortune"],
        "carry": "KaiSa",
    }
    
    strategy = SimpleStrategy(comp_config)
    plan = strategy.decide(snapshot)
    
    print(f"  Actions: {len(plan.actions)}")
    for action in plan.actions:
        print(f"    - {action.type.name}: {action}")
    print(f"  Notes: {plan.notes}")
    print(f"  Priority: {plan.priority}")
