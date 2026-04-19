"""
TFT Bot V5 strategy engines.

Implements economy planning, dynamic positioning, item recommendations,
and lightweight multi-comp scoring.
"""

from __future__ import annotations

from itertools import combinations

import config
from bot_types import EconomyPlan, ItemRecommendation, PositioningPlan, UISnapshot
from item_data import ITEM_RECIPES, get_component_targets, normalize_item_name


INTEREST_THRESHOLDS = (10, 20, 30, 40, 50)
TIER_SCORES = {"S": 40, "A": 30, "B": 20, "C": 10}
PIVOT_SCORE_MARGIN = 10
MIN_PIVOT_SIGNAL = 6


def _next_interest_threshold(gold: int) -> int:
    for threshold in INTEREST_THRESHOLDS:
        if gold <= threshold:
            return threshold
    return 50


def _stage_sort_key(stage: str) -> int:
    if not stage or "-" not in stage:
        return -1
    major, minor = stage.split("-", 1)
    if not major.isdigit() or not minor.isdigit():
        return -1
    return int(major) * 10 + int(minor)


def _stage_allowed(stage_key: int, min_stage: str, max_stage: str) -> bool:
    min_key = _stage_sort_key(min_stage)
    max_key = _stage_sort_key(max_stage)
    if min_key >= 0 and stage_key >= 0 and stage_key < min_key:
        return False
    if max_key >= 0 and stage_key >= 0 and stage_key > max_key:
        return False
    return True


class EconomyEngine:
    def __init__(self, comp: dict):
        self.comp = comp
        self.win_streak = 0
        self.loss_streak = 0
        self.last_hp = -1
        self.last_round_key = ""

    def sync_comp(self, comp: dict) -> None:
        self.comp = comp

    def observe_round(self, snapshot: UISnapshot) -> None:
        if not snapshot.round_key or snapshot.round_key == self.last_round_key:
            return

        if self.last_hp >= 0 and snapshot.hp >= 0:
            if snapshot.hp < self.last_hp:
                self.loss_streak += 1
                self.win_streak = 0
            elif self.last_round_key:
                self.win_streak += 1
                self.loss_streak = 0

        if snapshot.hp >= 0:
            self.last_hp = snapshot.hp

        self.last_round_key = snapshot.round_key

    def build_plan(self, snapshot: UISnapshot, copies_owned: dict[str, int]) -> EconomyPlan:
        economy_cfg = self.comp.get("economy", {})
        strategy_name = str(economy_cfg.get("strategy", "fast_8"))
        gold = max(0, snapshot.gold)
        next_interest = _next_interest_threshold(gold)

        default_floor = 50 if "slow_roll" in strategy_name or "fast" in strategy_name else 30
        hold_gold = int(economy_cfg.get("interest_floor", default_floor))
        hold_gold = min(50, max(0, hold_gold))

        panic_threshold = int(economy_cfg.get("panic_hp", 35))
        panic_mode = snapshot.hp >= 0 and snapshot.hp <= panic_threshold
        if panic_mode:
            hold_gold = min(hold_gold, int(economy_cfg.get("panic_hold_gold", 10)))

        target_level = config.get_target_level(self.comp, snapshot.stage)

        buy_xp_presses = 0
        if snapshot.level > 0 and target_level > snapshot.level:
            if "fast" in strategy_name and gold >= hold_gold + 4:
                buy_xp_presses = 1
            elif panic_mode and gold >= 4:
                buy_xp_presses = 1

        reroll_floor = int(economy_cfg.get("roll_down_to", hold_gold))
        reroll_budget = 0
        slow_roll_level = int(economy_cfg.get("slow_roll_level", self.comp.get("reroll_at_level", 7) or 7))
        reroll_target_level = int(self.comp.get("reroll_at_level", 0) or 0)

        if "slow_roll" in strategy_name and snapshot.level == slow_roll_level and gold > reroll_floor:
            reroll_budget = gold - reroll_floor
        elif reroll_target_level > 0 and snapshot.level == reroll_target_level and gold > reroll_floor:
            reroll_budget = gold - reroll_floor
        elif reroll_target_level == 0 and slow_roll_level > 0 and snapshot.level == slow_roll_level and gold > reroll_floor:
            # Fallback: if reroll_at_level is 0 (not set) but slow_roll_level is set, use slow_roll_level
            reroll_budget = gold - reroll_floor
        elif panic_mode and gold > int(economy_cfg.get("panic_roll_gold", 16)):
            reroll_budget = gold - int(economy_cfg.get("panic_roll_floor", 10))

        notes = []
        if target_level > 0:
            notes.append(f"target level {target_level}")
        if buy_xp_presses:
            notes.append("buy XP")
        if reroll_budget >= 2:
            notes.append(f"reroll budget {reroll_budget}g")
        if self.win_streak >= 2:
            notes.append(f"win streak {self.win_streak}")
        if self.loss_streak >= 2:
            notes.append(f"loss streak {self.loss_streak}")

        return EconomyPlan(
            strategy=strategy_name,
            hold_gold=hold_gold,
            next_interest_threshold=next_interest,
            target_level=target_level,
            buy_xp_presses=buy_xp_presses,
            reroll_budget=max(0, reroll_budget),
            panic_mode=panic_mode,
            win_streak=self.win_streak,
            loss_streak=self.loss_streak,
            notes=", ".join(notes),
        )

    def should_buy_unit(
        self,
        champion_name: str,
        champion_cost: int,
        current_gold: int,
        priority_rank: int,
        copies_owned: int,
        plan: EconomyPlan,
    ) -> bool:
        if champion_cost <= 0:
            champion_cost = 1

        if current_gold < champion_cost:
            return False

        remaining_gold = current_gold - champion_cost
        champion_name = config.normalize_champion_name(champion_name)

        is_carry = champion_name == self.comp.get("carry")
        is_core_unit = priority_rank <= 2
        would_upgrade = (copies_owned + 1) in {2, 3, 5, 6, 8, 9}

        if plan.panic_mode or is_carry or is_core_unit or would_upgrade:
            return True

        return remaining_gold >= plan.hold_gold


class ItemManager:
    def __init__(self, comp: dict):
        self.sync_comp(comp)

    def sync_comp(self, comp: dict) -> None:
        self.comp = comp
        self.item_priority = {
            config.normalize_champion_name(champion): [normalize_item_name(item) for item in items]
            for champion, items in comp.get("item_priority", {}).items()
        }

    def recommend(self, snapshot: UISnapshot) -> list[ItemRecommendation]:
        occupied_items = [item for item in snapshot.items if item.occupied]
        if len(occupied_items) < 2:
            return []

        carry = self.comp.get("carry")
        preferred_items = set(self.item_priority.get(carry, []))
        recommendations: list[ItemRecommendation] = []

        for left, right in combinations(occupied_items, 2):
            left_name = normalize_item_name(left.name)
            right_name = normalize_item_name(right.name)
            if not left_name or not right_name:
                continue

            result_item = ITEM_RECIPES.get(frozenset((left_name, right_name)))
            if not result_item:
                continue

            confidence = min(left.confidence or 0.55, right.confidence or 0.55)
            if normalize_item_name(result_item) in preferred_items:
                confidence += 0.25

            recommendations.append(
                ItemRecommendation(
                    slot_a=left.slot_index,
                    slot_b=right.slot_index,
                    result_item=result_item,
                    target_unit=carry,
                    confidence=min(confidence, 1.0),
                )
            )

        recommendations.sort(key=lambda rec: rec.confidence, reverse=True)
        return recommendations[:3]

    def carousel_priority(self) -> list[str]:
        return list(self.comp.get("carousel_priority", []))


class PositioningAI:
    def __init__(self, comp: dict):
        self.sync_comp(comp)

    def sync_comp(self, comp: dict) -> None:
        self.comp = comp

    def build_plan(self, snapshot: UISnapshot) -> PositioningPlan:
        positions = {
            config.normalize_champion_name(champion): (int(pos[0]), int(pos[1]))
            for champion, pos in self.comp.get("board_positions", {}).items()
        }
        if not positions:
            return PositioningPlan(mode="default", positions={}, notes="no board positions configured")

        mode = self._choose_mode(snapshot)
        carry = self.comp.get("carry")

        if mode == "anti_assassin" and carry in positions:
            carry_row, _carry_col = positions[carry]
            positions[carry] = (max(2, carry_row), 3)
            for champion, target in zip(self._support_units(positions, carry), [(2, 2), (2, 4)]):
                positions[champion] = target
        elif mode == "anti_shroud" and carry in positions:
            row, col = positions[carry]
            if col >= 3:
                positions[carry] = (row, max(1, col - 1))
            else:
                positions[carry] = (row, min(5, col + 1))
        elif mode == "spread":
            spread_targets = [(3, 0), (3, 3), (3, 6), (2, 1), (2, 5)]
            for champion, target in zip(self._backliners(positions, carry), spread_targets):
                positions[champion] = target
        elif mode == "backline":
            # Push carry to the very back row (row 3), center-ish
            if carry in positions:
                positions[carry] = (3, 3)
            backline_targets = [(3, 0), (3, 6), (3, 1), (3, 5), (2, 2), (2, 4)]
            for champion, target in zip(self._backliners(positions, carry), backline_targets):
                if champion != carry:
                    positions[champion] = target

        notes = {
            "anti_assassin": "pull carry to centre with peel nearby",
            "anti_shroud": "offset carry one hex to dodge linear utility",
            "spread": "spread backline across the row",
            "backline": "push carry and backliners to the back row",
        }.get(mode, "use default board positions")

        return PositioningPlan(mode=mode, positions=positions, notes=notes)

    def _choose_mode(self, snapshot: UISnapshot) -> str:
        positioning_cfg = self.comp.get("positioning", {})
        default_mode = str(positioning_cfg.get("default_mode", "adaptive"))
        if default_mode != "adaptive":
            return default_mode

        stage_key = _stage_sort_key(snapshot.stage)
        if positioning_cfg.get("anti_assassin", True) and stage_key >= 40:
            return "anti_assassin"
        if positioning_cfg.get("anti_shroud", True) and 0 <= snapshot.timer <= 7:
            return "anti_shroud"
        if snapshot.board_occupancy >= 7:
            return "spread"
        return "default"

    @staticmethod
    def _support_units(positions: dict[str, tuple[int, int]], carry: str) -> list[str]:
        backliners = [
            champion
            for champion, (row, _col) in positions.items()
            if champion != carry and row >= 2
        ]
        return backliners[:2]

    @staticmethod
    def _backliners(positions: dict[str, tuple[int, int]], carry: str) -> list[str]:
        ordered = sorted(
            (
                (champion, row, col)
                for champion, (row, col) in positions.items()
                if row >= 2 and champion != carry
            ),
            key=lambda item: (item[1], item[2]),
        )
        return [champion for champion, _row, _col in ordered]


class MultiCompBrain:
    def __init__(self, comp_library: list[dict]):
        self.comp_library = comp_library or []

    def choose_comp(
        self,
        snapshot: UISnapshot,
        copies_owned: dict[str, int],
        active_comp: dict | None = None,
    ) -> dict | None:
        if not self.comp_library:
            return None
        if len(self.comp_library) == 1:
            return self.comp_library[0]

        item_names = {
            normalize_item_name(item.name)
            for item in snapshot.items
            if item.name
        }

        stage_key = _stage_sort_key(snapshot.stage)
        scored_comps = []
        for comp in self.comp_library:
            score = self._score_comp(comp, snapshot, copies_owned, item_names)
            signal = self._pivot_signal(comp, copies_owned, item_names)
            scored_comps.append((comp, score, signal))

        best_comp, best_score, best_signal = max(scored_comps, key=lambda entry: entry[1])
        if active_comp is None:
            return best_comp

        active_entry = next(
            (entry for entry in scored_comps if entry[0].get("name") == active_comp.get("name")),
            None,
        )
        if active_entry is None:
            return best_comp

        active_score = active_entry[1]
        if best_comp.get("name") == active_comp.get("name"):
            return active_comp
        if not _stage_allowed(stage_key, best_comp.get("min_pivot_stage", ""), best_comp.get("max_pivot_stage", "")):
            return active_comp
        if best_signal < MIN_PIVOT_SIGNAL and stage_key < 32:
            return active_comp
        if best_score < active_score + PIVOT_SCORE_MARGIN:
            return active_comp
        return best_comp

    def _score_comp(
        self,
        comp: dict,
        snapshot: UISnapshot,
        copies_owned: dict[str, int],
        item_names: set[str],
    ) -> float:
        tier_score = TIER_SCORES.get(str(comp.get("tier", "B")).upper(), 0)
        champion_score = 0
        carry = comp.get("carry")
        comp_units = set(comp.get("champions", []))
        opener_units = set(comp.get("opener_units", []))
        stage_key = _stage_sort_key(snapshot.stage)

        for champion, count in copies_owned.items():
            if champion in comp_units:
                champion_score += count * 2
            if champion == carry:
                champion_score += count * 3
            if champion in opener_units and 0 <= stage_key <= 35:
                champion_score += count * 2

        desired_components = get_component_targets(comp.get("item_priority", {}).get(carry, []))
        for component_name in comp.get("carousel_priority", []):
            normalized_component = normalize_item_name(component_name)
            desired_components[normalized_component] = desired_components.get(normalized_component, 0) + 1
        item_score = sum(desired_components.get(component_name, 0) for component_name in item_names) * 5

        strategy = str(comp.get("economy", {}).get("strategy", "fast_8"))
        tempo_score = 0
        if "slow_roll" in strategy and snapshot.level > 0:
            slow_roll_level = int(comp.get("economy", {}).get("slow_roll_level", 7))
            tempo_score += 5 if snapshot.level <= slow_roll_level else -4
        elif "fast" in strategy and stage_key >= 30:
            tempo_score += max(0, snapshot.level)

        return tier_score + champion_score + item_score + tempo_score

    def _pivot_signal(
        self,
        comp: dict,
        copies_owned: dict[str, int],
        item_names: set[str],
    ) -> int:
        carry = comp.get("carry")
        comp_units = set(comp.get("champions", []))
        champion_signal = sum(count for champion, count in copies_owned.items() if champion in comp_units)
        desired_components = get_component_targets(comp.get("item_priority", {}).get(carry, []))
        for component_name in comp.get("carousel_priority", []):
            normalized_component = normalize_item_name(component_name)
            desired_components[normalized_component] = desired_components.get(normalized_component, 0) + 1
        item_signal = sum(desired_components.get(component_name, 0) for component_name in item_names)
        return champion_signal + item_signal


# Module public API
__all__ = [
    "EconomyEngine",
    "ItemManager",
    "PositioningAI",
    "MultiCompBrain",
]
