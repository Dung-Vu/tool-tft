"""
TFT Bot — Game State Machine (Core Version)

Drives automatic planning-round execution: shopping, positioning.
"""

from __future__ import annotations

import logging
import time

import board as brd
import config
import input_handler as inp
from bot_types import GamePhase, PositioningPlan, ShopSlotVision, UISnapshot
from strategy import PositioningAI

logger = logging.getLogger(__name__)

RECENT_SHOP_BUY_COOLDOWN_SECONDS = 1.0
BUY_SOURCE_MIN_CONFIDENCE = {
    "name_template": 0.62,
    "target_template": 0.28,
    "template": 0.60,
    "ocr": 0.58,
    "legacy": 1.0,
}
OCR_EXPECTED_COST_FALLBACK_CONFIDENCE = 0.90


class GameStateMachine:
    """Core state machine driving the TFT bot."""

    def __init__(
        self,
        comp: dict,
    ):
        self.comp = comp

        self.phase = GamePhase.IDLE
        self.position_priority = config.get_buy_priority(comp)
        self.buy_priority: list[str] = []
        self.buy_targets: set[str] = set()
        self.buy_rules: dict | None = None
        self.bench_champions: list[str] = []
        self.bench_slots: list[str | None] = [None] * len(brd.BENCH_SLOTS)
        self.board_champions: dict[str, tuple[int, int]] = {}
        self.board_occupied_positions: set[tuple[int, int]] = set()
        self.star_levels: dict[str, int] = {}
        self.round_count = 0
        self.gold = 0
        self.copies_owned: dict[str, int] = {}
        self.last_snapshot = UISnapshot()
        self.last_round_key = ""
        self.last_round_started_at = 0.0
        self.recent_shop_buys: dict[tuple[str, int, str, int], float] = {}
        self.last_buy_shop_signature = ""
        self.last_shop_log_signature: tuple[tuple[str, int], ...] | None = None
        self.last_shop_log_at = 0.0

        self.positioning_ai = PositioningAI(comp)
        self.last_positioning_plan = PositioningPlan()
        self.configure_buy_rules(None)
        self.auto_buy_enabled = True

    def sync_comp(self, comp: dict) -> None:
        """Update subsystems when the active comp changes."""
        self.comp = comp
        self.position_priority = config.get_buy_priority(comp)
        self.positioning_ai.sync_comp(comp)
        self.configure_buy_rules(self.buy_rules)

    def configure_buy_rules(self, buy_rules: dict | None) -> None:
        """Apply external buy-rules for MANUAL champion buying."""
        self.buy_rules = buy_rules
        self.buy_priority, self.buy_targets = config.resolve_buy_targets(self.comp, buy_rules)

    def toggle_auto_buy(self, enable: bool | None = None) -> bool:
        """Toggle auto-buy on/off. Returns new state."""
        if enable is not None:
            self.auto_buy_enabled = enable
        else:
            self.auto_buy_enabled = not self.auto_buy_enabled
        logger.info(f"  Auto-buy: {'ENABLED' if self.auto_buy_enabled else 'DISABLED'}")
        return self.auto_buy_enabled

    def observe(self, snapshot: UISnapshot) -> bool:
        """Ingest the latest UI snapshot and return True if a new planning round began."""
        previous_phase = self.phase
        self.last_snapshot = snapshot
        self.phase = snapshot.phase

        # Track gold for buy decisions
        if snapshot.gold >= 0:
            self.gold = snapshot.gold

        self.bench_slots = [self._normalize_name(champion) or None for champion in snapshot.bench[:len(brd.BENCH_SLOTS)]]
        while len(self.bench_slots) < len(brd.BENCH_SLOTS):
            self.bench_slots.append(None)
        self.bench_champions = [champion for champion in self.bench_slots if champion]
        self._refresh_board_from_snapshot(snapshot)
        self._update_copies_from_snapshot(snapshot)

        new_round = False
        has_round_signal = bool(snapshot.stage) or snapshot.timer >= 0
        has_shop_signal = any(snapshot.shop)
        planning_transition = snapshot.is_planning() and previous_phase not in {
            GamePhase.PLANNING,
            GamePhase.SHOPPING,
            GamePhase.POSITIONING,
        }
        signal_ok = has_round_signal or has_shop_signal or planning_transition
        round_identity = snapshot.round_key
        if not round_identity and planning_transition:
            round_identity = f"planning_transition:{int(time.time())}"

        if (
            snapshot.in_game
            and snapshot.is_planning()
            and round_identity
            and round_identity != self.last_round_key
            and signal_ok
            and (time.time() - self.last_round_started_at) >= 10.0
        ):
            self.round_count += 1
            self.last_round_key = round_identity
            self.last_round_started_at = time.time()
            new_round = True

        return new_round

    def play_round(
        self,
        snapshot: UISnapshot,
        shop_capture_callback,
        full_capture_callback,
        auto_positioning: bool = True,
    ) -> list[str | None]:
        """Execute one full planning phase: shopping and optional positioning."""
        if not snapshot.in_game:
            return [None] * 5

        logger.info(f"  play_round: auto_buy={self.auto_buy_enabled} positioning={auto_positioning}")
        if self.auto_buy_enabled:
            latest_snapshot, latest_shop = self._execute_shop_cycle(
                snapshot,
                shop_capture_callback,
                full_capture_callback if auto_positioning else None,
            )
        else:
            capture_callback = full_capture_callback if auto_positioning else shop_capture_callback
            _final_screen, final_snapshot = capture_callback()
            self.observe(final_snapshot)
            latest_snapshot = final_snapshot
            latest_shop = final_snapshot.shop

        if auto_positioning:
            self.last_positioning_plan = self.positioning_ai.build_plan(latest_snapshot)
            self._handle_positioning(latest_snapshot)

        self.phase = GamePhase.COMBAT

        return latest_shop

    def run_realtime_shop_tick(self, snapshot: UISnapshot) -> None:
        """Run a lightweight buy tick during planning for more responsive shopping."""
        if not snapshot.in_game or not snapshot.is_planning():
            return
        if not self.auto_buy_enabled:
            return
        if not any(snapshot.shop):
            self._log_no_target_detected(snapshot)
            return

        self.observe(snapshot)
        current_gold = snapshot.gold if snapshot.gold >= 0 else self.gold
        self._buy_from_shop(snapshot, current_gold)

    def _execute_shop_cycle(self, snapshot: UISnapshot, shop_capture_callback, final_capture_callback):
        current_gold = snapshot.gold if snapshot.gold >= 0 else self.gold
        latest_shop = snapshot.shop
        working_snapshot = snapshot

        _fresh_screen, fresh_snapshot = shop_capture_callback()
        self.observe(fresh_snapshot)
        working_snapshot = fresh_snapshot
        latest_shop = fresh_snapshot.shop

        _initial_buys, current_gold = self._buy_from_shop(working_snapshot, current_gold)

        capture_callback = final_capture_callback or shop_capture_callback
        _final_screen, final_snapshot = capture_callback()
        self.observe(final_snapshot)
        latest_shop = final_snapshot.shop

        return final_snapshot, latest_shop

    def _buy_from_shop(self, snapshot: UISnapshot, current_gold: int) -> tuple[list[str], int]:
        """Buy champions from shop based on validated buy-target detections."""
        started_at = time.perf_counter()
        bought_units: list[str] = []
        current_time = time.monotonic()

        if not snapshot.in_game or not snapshot.is_planning():
            return bought_units, current_gold

        if not any(snapshot.shop):
            if self.buy_targets:
                logger.info("  Buy skipped: no buy target detected in shop (targets=%s)", self.buy_priority[:5])
            else:
                logger.info("  Buy skipped: shop empty")
            return bought_units, current_gold

        if not self._has_confirmed_or_inferred_shop_cost(snapshot):
            logger.info("  Buy skipped: shop not confirmed (no confident target details)")
            return bought_units, current_gold

        self._prune_recent_shop_buys(current_time)
        shop_signature = self._snapshot_shop_signature(snapshot)
        self._sync_recent_shop_signature(shop_signature)

        verbose_shop_log = self._should_log_shop_scan(snapshot, current_time)
        detected_champions = [name for name in snapshot.shop if name]
        if verbose_shop_log:
            logger.info(f"  Buy check: shop={detected_champions} | targets={self.buy_priority[:5]}")

        for slot_idx, champ_name in enumerate(snapshot.shop):
            if not champ_name:
                continue
            champion_name = self._normalize_name(champ_name)
            if not champion_name:
                if verbose_shop_log:
                    logger.info(f"  Skip slot {slot_idx}: normalize failed for '{champ_name}'")
                continue
            if champion_name not in self.buy_targets:
                if verbose_shop_log:
                    logger.info(f"  Skip slot {slot_idx}: {champion_name} not in buy_targets")
                continue

            detail = self._get_shop_detail_for_slot(snapshot, slot_idx, champion_name)
            if not self._shop_detail_is_confident(detail):
                if verbose_shop_log:
                    logger.info(
                        "  Skip slot %s: %s low-confidence source=%s conf=%.2f",
                        slot_idx,
                        champion_name,
                        detail.source or "?",
                        detail.confidence,
                    )
                continue

            config_cost = config.get_champion_cost(champion_name)
            slot_cost = self._resolve_shop_detail_cost(detail, config_cost)
            if slot_cost <= 0:
                if verbose_shop_log:
                    logger.info(f"  Skip slot {slot_idx}: {champion_name} cost not confirmed")
                continue

            champ_cost = slot_cost
            recent_buy_key = (shop_signature, slot_idx, champion_name, champ_cost)
            if recent_buy_key in self.recent_shop_buys:
                if verbose_shop_log:
                    logger.info(f"  Skip slot {slot_idx}: {champion_name} recently bought")
                continue
            
            bench_idx = self._find_empty_bench_slot(snapshot)

            slot_coords = brd.get_shop_slot_center(slot_idx)
            click_started_at = time.perf_counter()
            inp.fast_click(slot_coords[0], slot_coords[1])
            click_elapsed_ms = (time.perf_counter() - click_started_at) * 1000.0
            self.recent_shop_buys[recent_buy_key] = current_time

            # Track gold even if we don't check it
            current_gold -= champ_cost if current_gold >= champ_cost else 0
            bought_units.append(champion_name)
            logger.info(
                "  BOUGHT %s for %sg (bench=%s click=%.1fms)",
                champion_name,
                champ_cost,
                bench_idx,
                click_elapsed_ms,
            )
            if bench_idx is not None:
                if bench_idx < len(snapshot.bench):
                    snapshot.bench[bench_idx] = champion_name
                if bench_idx < len(self.bench_slots):
                    self.bench_slots[bench_idx] = champion_name
                self.bench_champions = [champion for champion in self.bench_slots if champion]

        elapsed_ms = (time.perf_counter() - started_at) * 1000.0
        if bought_units or elapsed_ms >= 80.0:
            logger.info("    [PERF] buy_from_shop %.1fms bought=%s", elapsed_ms, len(bought_units))
        return bought_units, current_gold

    def _snapshot_shop_signature(self, snapshot: UISnapshot) -> str:
        if snapshot.shop_signature:
            return snapshot.shop_signature
        return repr(
            tuple(
                (
                    self._normalize_name(snapshot.shop[idx]) if idx < len(snapshot.shop) else "",
                    int(snapshot.shop_costs[idx]) if idx < len(snapshot.shop_costs) else 0,
                )
                for idx in range(5)
            )
        )

    def _sync_recent_shop_signature(self, shop_signature: str) -> None:
        if shop_signature == self.last_buy_shop_signature:
            return
        self.last_buy_shop_signature = shop_signature
        self.recent_shop_buys.clear()

    def _get_shop_detail_for_slot(
        self,
        snapshot: UISnapshot,
        slot_idx: int,
        champion_name: str,
    ) -> ShopSlotVision:
        if 0 <= slot_idx < len(snapshot.shop_details):
            detail = snapshot.shop_details[slot_idx]
            if self._normalize_name(detail.name) == champion_name:
                return detail

        slot_cost = snapshot.shop_costs[slot_idx] if slot_idx < len(snapshot.shop_costs) else 0
        return ShopSlotVision(
            slot=slot_idx,
            name=champion_name,
            cost=slot_cost,
            source="legacy",
            confidence=1.0 if slot_cost > 0 else 0.0,
            margin=1.0 if slot_cost > 0 else 0.0,
            signature=self._snapshot_shop_signature(snapshot),
        )

    @staticmethod
    def _shop_detail_is_confident(detail: ShopSlotVision) -> bool:
        minimum_confidence = BUY_SOURCE_MIN_CONFIDENCE.get(detail.source, 1.0)
        return bool(detail.name) and detail.confidence >= minimum_confidence

    def _has_confirmed_or_inferred_shop_cost(self, snapshot: UISnapshot) -> bool:
        if any(cost > 0 for cost in snapshot.shop_costs[:5]):
            return True
        for detail in snapshot.shop_details[:5]:
            if not detail.name:
                continue
            champion_name = self._normalize_name(detail.name)
            if not champion_name or champion_name not in self.buy_targets:
                continue
            if not self._shop_detail_is_confident(detail):
                continue
            if self._resolve_shop_detail_cost(detail, config.get_champion_cost(champion_name)) > 0:
                return True
        return False

    @staticmethod
    def _resolve_shop_detail_cost(detail: ShopSlotVision, config_cost: int) -> int:
        if (
            config_cost > 0
            and detail.source == "ocr"
            and detail.cost <= 0
            and detail.confidence < OCR_EXPECTED_COST_FALLBACK_CONFIDENCE
        ):
            return 0
        if config_cost > 0 and detail.source != "legacy":
            return config_cost
        if (
            config_cost > 0
            and detail.source == "legacy"
            and detail.cost > 0
        ):
            return config_cost
        if detail.cost > 0:
            return detail.cost
        return 0

    def _should_log_shop_scan(self, snapshot: UISnapshot, current_time: float) -> bool:
        signature = tuple(
            (
                self._normalize_name(snapshot.shop[idx]) if idx < len(snapshot.shop) else "",
                int(snapshot.shop_costs[idx]) if idx < len(snapshot.shop_costs) else 0,
            )
            for idx in range(5)
        )
        if signature != self.last_shop_log_signature or (current_time - self.last_shop_log_at) >= 1.5:
            self.last_shop_log_signature = signature
            self.last_shop_log_at = current_time
            return True
        return False

    def _log_no_target_detected(self, snapshot: UISnapshot) -> None:
        if not self.buy_targets:
            return
        current_time = time.monotonic()
        if self._should_log_shop_scan(snapshot, current_time):
            logger.info("  No buy target detected in shop (targets=%s)", self.buy_priority[:5])

    def _prune_recent_shop_buys(self, current_time: float | None = None) -> None:
        now = time.monotonic() if current_time is None else current_time
        stale_keys = [
            key
            for key, bought_at in self.recent_shop_buys.items()
            if (now - bought_at) >= RECENT_SHOP_BUY_COOLDOWN_SECONDS
        ]
        for key in stale_keys:
            self.recent_shop_buys.pop(key, None)

    def _handle_positioning(self, snapshot: UISnapshot) -> None:
        if not self.last_positioning_plan.positions:
            return

        current_board = dict(self.board_champions)
        occupied_positions = {(unit.row, unit.col) for unit in snapshot.board_units}
        placed_count = 0
        moved_count = 0

        for champ_name in self.position_priority:
            target_pos = self.last_positioning_plan.positions.get(champ_name)
            if target_pos is None:
                continue
            if champ_name in current_board and current_board[champ_name] != target_pos:
                target_occupant = next(
                    (tracked_name for tracked_name, tracked_pos in current_board.items() if tracked_pos == target_pos),
                    None,
                )
                if target_occupant and target_occupant != champ_name:
                    swap_target = self.last_positioning_plan.positions.get(target_occupant)
                    if swap_target == current_board[champ_name]:
                        from_coords = brd.get_board_hex_coords(*current_board[champ_name])
                        to_coords = brd.get_board_hex_coords(*target_pos)
                        logger.info(f"    Swap {champ_name} <-> {target_occupant}")
                        inp.drag(from_coords[0], from_coords[1], to_coords[0], to_coords[1])
                        current_position = current_board[champ_name]
                        current_board[champ_name] = target_pos
                        current_board[target_occupant] = current_position
                        moved_count += 1
                        time.sleep(0.12)
                        continue
                    continue

                from_coords = brd.get_board_hex_coords(*current_board[champ_name])
                to_coords = brd.get_board_hex_coords(*target_pos)
                logger.info(f"    Reposition {champ_name}: {current_board[champ_name]} -> {target_pos}")
                inp.drag(from_coords[0], from_coords[1], to_coords[0], to_coords[1])
                occupied_positions.discard(current_board[champ_name])
                occupied_positions.add(target_pos)
                current_board[champ_name] = target_pos
                moved_count += 1
                time.sleep(0.12)
                continue

            if champ_name in current_board:
                continue

            if target_pos in occupied_positions:
                continue
            bench_idx = self._find_bench_index(snapshot, champ_name)
            if bench_idx is None:
                continue

            bench_coords = brd.get_bench_slot_center(bench_idx)
            board_coords = brd.get_board_hex_coords(*target_pos)
            logger.info(f"    Place {champ_name}: bench[{bench_idx}] -> board{target_pos}")
            inp.drag(bench_coords[0], bench_coords[1], board_coords[0], board_coords[1])
            current_board[champ_name] = target_pos
            occupied_positions.add(target_pos)
            if bench_idx < len(snapshot.bench):
                snapshot.bench[bench_idx] = None
            if bench_idx < len(self.bench_slots):
                self.bench_slots[bench_idx] = None
            self.bench_champions = [champion for champion in self.bench_slots if champion]
            placed_count += 1
            time.sleep(0.12)

        self.board_champions = current_board
        self.board_occupied_positions = occupied_positions
        if placed_count or moved_count:
            logger.info(f"    Positioning done: placed {placed_count}, moved {moved_count}")

    def _find_bench_index(self, snapshot: UISnapshot, champ_name: str) -> int | None:
        normalized_target = self._normalize_name(champ_name)
        for idx, bench_name in enumerate(snapshot.bench):
            if self._normalize_name(bench_name) == normalized_target:
                return idx
        for idx, bench_name in enumerate(self.bench_slots):
            if self._normalize_name(bench_name) == normalized_target:
                return idx
        return None

    def _refresh_board_from_snapshot(self, snapshot: UISnapshot) -> None:
        occupied_positions = {(unit.row, unit.col) for unit in snapshot.board_units}
        self.board_occupied_positions = occupied_positions

        if not occupied_positions:
            self.board_champions = {}
            self.star_levels = {}
            return

        previous_board = {
            champion_name: position
            for champion_name, position in self.board_champions.items()
            if position in occupied_positions
        }
        observed_positions: dict[str, list[tuple[int, int]]] = {}
        star_by_position = {}
        for unit in snapshot.board_units:
            position = (unit.row, unit.col)
            star_by_position[position] = unit.star_level
            if unit.name:
                observed_positions.setdefault(unit.name, []).append(position)

        resolved_board: dict[str, tuple[int, int]] = {}
        used_positions: set[tuple[int, int]] = set()

        for champion_name, previous_position in previous_board.items():
            choices = observed_positions.get(champion_name, [])
            if previous_position in choices and previous_position not in used_positions:
                resolved_board[champion_name] = previous_position
                used_positions.add(previous_position)

        for champion_name, choices in observed_positions.items():
            if champion_name in resolved_board:
                continue
            available_choices = [position for position in choices if position not in used_positions]
            if len(available_choices) == 1:
                resolved_board[champion_name] = available_choices[0]
                used_positions.add(available_choices[0])

        self.board_champions = resolved_board
        self.star_levels = {
            champion_name: star_by_position.get(position, 1)
            for champion_name, position in self.board_champions.items()
        }

    def _update_copies_from_snapshot(self, snapshot: UISnapshot) -> None:
        observed_counts: dict[str, int] = {}

        for champ_name in snapshot.bench:
            normalized_name = self._normalize_name(champ_name)
            if not normalized_name:
                continue
            observed_counts[normalized_name] = observed_counts.get(normalized_name, 0) + 1

        for unit in snapshot.board_units:
            normalized_name = self._normalize_name(unit.name)
            if not normalized_name:
                continue
            observed_counts[normalized_name] = observed_counts.get(normalized_name, 0) + 1

        for champ_name, count in observed_counts.items():
            self.copies_owned[champ_name] = max(self.copies_owned.get(champ_name, 0), count)

    @staticmethod
    def _normalize_name(name: str | None) -> str:
        return config.normalize_champion_name(name)

    @staticmethod
    def _board_has_space(snapshot: UISnapshot) -> bool:
        if snapshot.level <= 0:
            return False
        return snapshot.board_occupancy < snapshot.level

    @staticmethod
    def _bench_has_space(snapshot: UISnapshot) -> bool:
        return any(not slot for slot in snapshot.bench[:len(brd.BENCH_SLOTS)])

    @staticmethod
    def _find_empty_bench_slot(snapshot: UISnapshot) -> int | None:
        for idx, bench_name in enumerate(snapshot.bench[:len(brd.BENCH_SLOTS)]):
            if not bench_name:
                return idx
        return None


__all__ = ["GameStateMachine"]
