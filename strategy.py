"""TFT Bot V5 strategy engines."""

from __future__ import annotations

import config
from bot_types import EconomyPlan, PositioningPlan, UISnapshot


INTEREST_THRESHOLDS = (10, 20, 30, 40, 50)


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

    def build_plan(self, snapshot: UISnapshot) -> EconomyPlan:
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


__all__ = [
    "EconomyEngine",
    "PositioningAI",
]
