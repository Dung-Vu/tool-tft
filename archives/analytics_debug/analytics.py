"""
TFT Bot V5 analytics logging.

Writes round-by-round and per-game telemetry to JSONL for later analysis.
"""

from __future__ import annotations

import json
import os
import time
from dataclasses import asdict, is_dataclass
from enum import Enum
from typing import Any

from bot_types import EconomyPlan, PositioningPlan, UISnapshot


def _json_ready(value: Any) -> Any:
    if isinstance(value, Enum):
        return value.value
    if is_dataclass(value):
        return {key: _json_ready(inner) for key, inner in asdict(value).items()}
    if isinstance(value, dict):
        return {str(key): _json_ready(inner) for key, inner in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_ready(inner) for inner in value]
    return value


class AnalyticsLogger:
    def __init__(self, logs_dir: str = "logs"):
        self.logs_dir = logs_dir
        os.makedirs(self.logs_dir, exist_ok=True)
        self.round_log_path = os.path.join(self.logs_dir, "tft_rounds.jsonl")
        self.game_log_path = os.path.join(self.logs_dir, "tft_games.jsonl")
        self.current_game_id: str | None = None
        self.current_game_comp: str | None = None
        self.game_started_at = 0.0
        self.logged_rounds: set[str] = set()

    def start_game(self, comp_name: str) -> None:
        if self.current_game_id:
            return
        self.current_game_id = time.strftime("%Y%m%d_%H%M%S")
        self.current_game_comp = comp_name
        self.game_started_at = time.time()
        self.logged_rounds.clear()

    def record_round(
        self,
        snapshot: UISnapshot,
        comp_name: str,
        economy_plan: EconomyPlan,
        positioning_plan: PositioningPlan,
        bought_units: list[str],
        notes: str = "",
    ) -> None:
        self.start_game(comp_name)
        round_key = snapshot.round_key or f"manual_{int(snapshot.screen_timestamp)}"
        if round_key in self.logged_rounds:
            return

        payload = {
            "game_id": self.current_game_id,
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
            "comp": comp_name,
            "round_key": round_key,
            "stage": snapshot.stage,
            "phase": snapshot.phase,
            "timer": snapshot.timer,
            "gold": snapshot.gold,
            "level": snapshot.level,
            "hp": snapshot.hp,
            "board_occupancy": snapshot.board_occupancy,
            "shop": snapshot.shop,
            "bench": snapshot.bench,
            "items": snapshot.items,
            "economy": economy_plan,
            "positioning": positioning_plan,
            "bought_units": bought_units,
            "notes": notes,
        }
        self._append_jsonl(self.round_log_path, payload)
        self.logged_rounds.add(round_key)

    def record_game_end(
        self,
        final_snapshot: UISnapshot | None,
        result: str,
        placement: int | None = None,
    ) -> None:
        if not self.current_game_id:
            return

        payload = {
            "game_id": self.current_game_id,
            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
            "comp": self.current_game_comp,
            "placement": placement,
            "result": result,
            "duration_seconds": round(time.time() - self.game_started_at, 2),
            "final_snapshot": final_snapshot,
        }
        self._append_jsonl(self.game_log_path, payload)
        self.current_game_id = None
        self.current_game_comp = None
        self.game_started_at = 0.0
        self.logged_rounds.clear()

    def _append_jsonl(self, filepath: str, payload: dict) -> None:
        with open(filepath, "a", encoding="utf-8") as handle:
            handle.write(json.dumps(_json_ready(payload), ensure_ascii=False) + "\n")


# Module public API
__all__ = [
    "AnalyticsLogger",
]