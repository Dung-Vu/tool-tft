"""TFT Bot V5 strategy engines."""

from __future__ import annotations

import config
from bot_types import PositioningPlan, UISnapshot


def _stage_sort_key(stage: str) -> int:
    if not stage or "-" not in stage:
        return -1
    major, minor = stage.split("-", 1)
    if not major.isdigit() or not minor.isdigit():
        return -1
    return int(major) * 10 + int(minor)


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
        carry = config.normalize_champion_name(self.comp.get("carry"))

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
    "PositioningAI",
]
