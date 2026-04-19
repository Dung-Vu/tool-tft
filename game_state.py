"""
TFT Bot — Game State Machine (V5)

Drives automatic planning-round execution using UI snapshots, economy planning,
item management, dynamic positioning, and analytics logging.

Hybrid LCU + Vision: Dùng DataFusionEngine để fuse data từ 2 sources.
"""

from __future__ import annotations

import logging
import time

import board as brd
import config
import input_handler as inp
from analytics import AnalyticsLogger
from bot_types import EconomyPlan, GamePhase, PositioningPlan, UISnapshot
from strategy import EconomyEngine, ItemManager, MultiCompBrain, PositioningAI
from data_fusion import DataFusionEngine

logger = logging.getLogger(__name__)


class GameStateMachine:
    """Core state machine driving the TFT bot.

    Uses DataFusionEngine for hybrid LCU + Vision data.
    """

    def __init__(
        self,
        comp: dict,
        champion_templates: dict,
        comp_library: list[dict] | None = None,
        analytics_logger: AnalyticsLogger | None = None,
        data_fusion: DataFusionEngine | None = None,
    ):
        self.comp = comp
        self.comp_library = comp_library or [comp]
        self.champion_templates = champion_templates
        self.analytics = analytics_logger
        self.fusion = data_fusion  # DataFusionEngine for hybrid data

        self.phase = GamePhase.IDLE
        self.buy_priority = config.get_buy_priority(comp)
        self.bench_champions: list[str] = []
        self.board_champions: dict[str, tuple[int, int]] = {}
        self.board_occupied_positions: set[tuple[int, int]] = set()
        self.star_levels: dict[str, int] = {}
        self.round_count = 0
        self.gold = 0
        self.copies_owned: dict[str, int] = {}
        self.last_snapshot = UISnapshot()
        self.last_round_key = ""
        self.last_round_started_at = 0.0

        self.economy = EconomyEngine(comp)
        self.item_manager = ItemManager(comp)
        self.positioning_ai = PositioningAI(comp)
        self.comp_brain = MultiCompBrain(self.comp_library)
        self.last_economy_plan = EconomyPlan()
        self.last_positioning_plan = PositioningPlan()
        self.last_item_recommendations = []

        logger.info(f"  Comp loaded: {comp['name']}")
        logger.info(f"  Buy priority: {self.buy_priority}")
        if self.fusion:
            logger.info(f"  Data fusion: {'enabled' if self.fusion.use_lcu else 'disabled'}")

    def sync_comp(self, comp: dict) -> None:
        """Update every V5 subsystem when the active comp changes."""
        self.comp = comp
        self.buy_priority = config.get_buy_priority(comp)
        self.economy.sync_comp(comp)
        self.item_manager.sync_comp(comp)
        self.positioning_ai.sync_comp(comp)

    def observe(self, snapshot: UISnapshot) -> bool:
        """Ingest the latest UI snapshot and return True if a new planning round began.

        Uses fusion engine for gold/HP/level data when LCU available.
        """
        self.last_snapshot = snapshot
        self.phase = snapshot.phase

        if self.fusion:
            self.fusion.update_from_snapshot(snapshot)

        # Get gold from fusion engine (LCU > Vision priority)
        if self.fusion:
            fused_gold = self.fusion.get_gold()
            if fused_gold > 0:
                self.gold = fused_gold
            elif snapshot.gold >= 0:
                self.gold = snapshot.gold
        elif snapshot.gold >= 0:
            self.gold = snapshot.gold

        self.bench_champions = [champion for champion in snapshot.bench if champion]
        self._refresh_board_from_snapshot(snapshot)
        self._update_copies_from_snapshot(snapshot)

        new_round = False
        if (
            snapshot.in_game
            and snapshot.is_planning()
            and snapshot.round_key
            and snapshot.round_key != self.last_round_key
            and (time.time() - self.last_round_started_at) >= 10.0
        ):
            self.round_count += 1
            self.last_round_key = snapshot.round_key
            self.last_round_started_at = time.time()
            self.economy.observe_round(snapshot)
            new_round = True

        return new_round

    def play_round(self, snapshot: UISnapshot, capture_callback) -> list[str | None]:
        """Execute one full planning phase: economy, shopping, items, and positioning."""
        if not snapshot.in_game:
            return [None] * 5

        # Log data source
        if self.fusion:
            data_source = self.fusion.get_data_source()
            source_name = {'l': 'LCU', 'v': 'Vision', 'c': 'Cached'}.get(data_source, '?')
            logger.debug(f"  Data source: {source_name}")

        selected_comp = self.comp_brain.choose_comp(snapshot, self.copies_owned, active_comp=self.comp)
        if selected_comp and selected_comp["name"] != self.comp["name"]:
            logger.info(f"  Pivoting active comp: {self.comp['name']} -> {selected_comp['name']}")
            self.sync_comp(selected_comp)

        self.last_economy_plan = self.economy.build_plan(snapshot, self.copies_owned)

        logger.info(
            f"\n  === Round {self.round_count} === "
            f"{snapshot.stage or 'Unknown Stage'} | {snapshot.phase.value.upper()} ==="
        )
        logger.info(
            f"  Economy: {self.last_economy_plan.strategy} | "
            f"hold {self.last_economy_plan.hold_gold}g | "
            f"next interest {self.last_economy_plan.next_interest_threshold}g | "
            f"streak W{self.last_economy_plan.win_streak}/L{self.last_economy_plan.loss_streak}"
        )

        latest_snapshot, latest_shop, bought_units = self._execute_shop_cycle(snapshot, capture_callback)

        self.last_item_recommendations = self.item_manager.recommend(latest_snapshot)
        if self.last_item_recommendations:
            top_item = self.last_item_recommendations[0]
            logger.info(
                f"  Item plan: combine slot {top_item.slot_a} + {top_item.slot_b} -> "
                f"{top_item.result_item} for {top_item.target_unit or 'best unit'}"
            )
        self._handle_item_management(latest_snapshot)

        self.last_positioning_plan = self.positioning_ai.build_plan(latest_snapshot)
        logger.info(f"  Positioning mode: {self.last_positioning_plan.mode}")
        self._handle_positioning(latest_snapshot)

        self.phase = GamePhase.COMBAT

        if self.analytics:
            note_parts = [part for part in [self.last_economy_plan.notes, self.last_positioning_plan.notes] if part]
            if self.last_item_recommendations:
                note_parts.append(self.last_item_recommendations[0].result_item)
            self.analytics.record_round(
                latest_snapshot,
                self.comp["name"],
                self.last_economy_plan,
                self.last_positioning_plan,
                bought_units,
                notes=" | ".join(note_parts),
            )

        return latest_shop

    def report_game_end(self, result: str, placement: int | None = None) -> None:
        """Flush game-end analytics if a tracked game is active."""
        if self.analytics:
            self.analytics.record_game_end(self.last_snapshot, result=result, placement=placement)
        # Clear action log to prevent stale data from bleeding into next game
        if inp.is_dry_run():
            inp.clear_action_log()

    def sell_from_bench(self, bench_idx: int) -> None:
        """Sell a champion from bench using the TFT hotkey."""
        if bench_idx < 0 or bench_idx >= len(brd.BENCH_SLOTS):
            return

        champ_name = None
        if bench_idx < len(self.last_snapshot.bench):
            champ_name = self.last_snapshot.bench[bench_idx]
        if not champ_name and bench_idx < len(self.bench_champions):
            champ_name = self.bench_champions[bench_idx]
        if not champ_name:
            return

        logger.info(f"    Selling {champ_name} from bench[{bench_idx}]")
        bench_coords = brd.get_bench_slot_center(bench_idx)
        inp.click(bench_coords[0], bench_coords[1])
        time.sleep(0.15)
        inp.press_key("e")

        if bench_idx < len(self.last_snapshot.bench):
            self.last_snapshot.bench[bench_idx] = None
        if champ_name in self.copies_owned:
            self.copies_owned[champ_name] = max(0, self.copies_owned[champ_name] - 1)
        if champ_name in self.bench_champions:
            self.bench_champions.remove(champ_name)

    def get_status(self) -> str:
        """Get a human-readable status string."""
        stage = self.last_snapshot.stage or "?"
        hp = self.last_snapshot.hp if self.last_snapshot.hp >= 0 else "?"
        level = self.last_snapshot.level if self.last_snapshot.level >= 0 else "?"
        return (
            f"Phase: {self.phase.value} | Stage: {stage} | Round: {self.round_count} | "
            f"HP: {hp} | Level: {level} | Bench: {len(self.bench_champions)} | "
            f"Board: {len(self.board_occupied_positions)} occupied, {len(self.board_champions)} tracked | "
            f"Carry copies: {self.copies_owned.get(self.comp.get('carry', ''), 0)}"
        )

    def _execute_shop_cycle(self, snapshot: UISnapshot, capture_callback):
        current_gold = snapshot.gold if snapshot.gold >= 0 else self.gold
        latest_shop = snapshot.shop
        bought_units: list[str] = []
        working_snapshot = snapshot

        initial_buys, current_gold = self._buy_from_shop(working_snapshot, current_gold)
        bought_units.extend(initial_buys)

        for _ in range(self.last_economy_plan.buy_xp_presses):
            if current_gold < 4:
                break
            logger.info("    Buying XP (economy engine)")
            inp.buy_xp()
            current_gold -= 4
            time.sleep(0.35)

        reroll_budget = min(self.last_economy_plan.reroll_budget, current_gold)
        max_rerolls = min(8, reroll_budget // 2)
        for reroll_index in range(max_rerolls):
            if current_gold < 2 or reroll_budget < 2:
                break

            logger.info(f"    Reroll #{reroll_index + 1}")
            inp.refresh_shop()
            current_gold -= 2
            reroll_budget -= 2
            time.sleep(0.45)

            _reroll_screen, reroll_snapshot = capture_callback()
            self.observe(reroll_snapshot)
            working_snapshot = reroll_snapshot
            latest_shop = reroll_snapshot.shop

            reroll_buys, current_gold = self._buy_from_shop(reroll_snapshot, current_gold)
            bought_units.extend(reroll_buys)

            if self._carry_completed():
                logger.info("    Carry reached core copy target, stopping rerolls")
                break

        _final_screen, final_snapshot = capture_callback()
        self.observe(final_snapshot)
        latest_shop = final_snapshot.shop

        return final_snapshot, latest_shop, bought_units

    def _buy_from_shop(self, snapshot: UISnapshot, current_gold: int) -> tuple[list[str], int]:
        bought_units: list[str] = []

        if not any(snapshot.shop):
            logger.warning("    Shop scan returned no confident matches")
            return bought_units, current_gold

        shop_display = []
        for slot_idx in range(5):
            name = snapshot.shop[slot_idx] or "?"
            cost = snapshot.shop_costs[slot_idx] if slot_idx < len(snapshot.shop_costs) else 0
            cost_display = cost if cost > 0 else "?"
            shop_display.append(f"{name}({cost_display}g)")
        logger.info(f"  Shop: {' | '.join(shop_display)}")

        for slot_idx, champ_name in enumerate(snapshot.shop):
            if not champ_name:
                continue
            if not config.should_buy(champ_name, self.comp):
                continue

            current_copies = self.copies_owned.get(champ_name, 0)
            if current_copies >= 9:
                continue

            if champ_name not in self.buy_priority:
                priority_rank = len(self.buy_priority) + 1
            else:
                priority_rank = self.buy_priority.index(champ_name)

            champ_cost = 0
            if slot_idx < len(snapshot.shop_costs) and snapshot.shop_costs[slot_idx] > 0:
                champ_cost = snapshot.shop_costs[slot_idx]
            if champ_cost <= 0:
                champ_cost = config.get_champion_cost(champ_name)
            if champ_cost <= 0:
                logger.warning(f"    Skipping {champ_name}: unknown cost and slot color detection failed")
                continue

            if not self.economy.should_buy_unit(
                champ_name,
                champ_cost,
                current_gold,
                priority_rank,
                current_copies,
                self.last_economy_plan,
            ):
                continue

            logger.info(f"    Buying {champ_name} ({champ_cost}g) from slot {slot_idx}")
            slot_coords = brd.get_shop_slot_center(slot_idx)
            inp.click(slot_coords[0], slot_coords[1])
            time.sleep(0.25)

            current_gold -= champ_cost
            self.bench_champions.append(champ_name)
            self.copies_owned[champ_name] = current_copies + 1
            bought_units.append(champ_name)

        return bought_units, current_gold

    def _handle_item_management(self, snapshot: UISnapshot) -> None:
        if not self.last_item_recommendations:
            return

        for recommendation in self.last_item_recommendations[:1]:
            if recommendation.slot_a == recommendation.slot_b:
                continue

            slot_a = next((item for item in snapshot.items if item.slot_index == recommendation.slot_a), None)
            slot_b = next((item for item in snapshot.items if item.slot_index == recommendation.slot_b), None)
            if not slot_a or not slot_a.occupied or not slot_b or not slot_b.occupied:
                continue

            from_coords = brd.get_item_bench_slot_center(recommendation.slot_a)
            to_coords = brd.get_item_bench_slot_center(recommendation.slot_b)
            logger.info(
                f"    Combining item slots {recommendation.slot_a} + {recommendation.slot_b} -> "
                f"{recommendation.result_item}"
            )
            inp.drag(from_coords[0], from_coords[1], to_coords[0], to_coords[1])
            time.sleep(0.3)

    def _handle_positioning(self, snapshot: UISnapshot) -> None:
        if not self.last_positioning_plan.positions:
            return

        current_board = dict(self.board_champions)
        occupied_positions = {(unit.row, unit.col) for unit in snapshot.board_units}
        placed_count = 0
        moved_count = 0

        for champ_name in self.buy_priority:
            target_pos = self.last_positioning_plan.positions.get(champ_name)
            if target_pos is None:
                continue

            if champ_name in current_board and current_board[champ_name] != target_pos:
                target_occupant = next(
                    (tracked_name for tracked_name, tracked_pos in current_board.items() if tracked_pos == target_pos),
                    None,
                )
                if target_occupant and target_occupant != champ_name:
                    continue

                from_coords = brd.get_board_hex_coords(*current_board[champ_name])
                to_coords = brd.get_board_hex_coords(*target_pos)
                logger.info(f"    Reposition {champ_name}: {current_board[champ_name]} -> {target_pos}")
                inp.drag(from_coords[0], from_coords[1], to_coords[0], to_coords[1])
                occupied_positions.discard(current_board[champ_name])
                occupied_positions.add(target_pos)
                current_board[champ_name] = target_pos
                moved_count += 1
                time.sleep(0.35)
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
            logger.info(f"    Placing {champ_name}: bench[{bench_idx}] -> board{target_pos}")
            inp.drag(bench_coords[0], bench_coords[1], board_coords[0], board_coords[1])
            current_board[champ_name] = target_pos
            occupied_positions.add(target_pos)
            if bench_idx < len(snapshot.bench):
                snapshot.bench[bench_idx] = None
            if champ_name in self.bench_champions:
                self.bench_champions.remove(champ_name)
            placed_count += 1
            time.sleep(0.35)

        self.board_champions = current_board
        self.board_occupied_positions = occupied_positions
        if placed_count or moved_count:
            logger.info(f"    Positioning complete: placed {placed_count}, moved {moved_count}")

    def _find_bench_index(self, snapshot: UISnapshot, champ_name: str) -> int | None:
        for idx, bench_name in enumerate(snapshot.bench):
            if bench_name == champ_name:
                return idx

        for idx, bench_name in enumerate(self.bench_champions):
            if bench_name == champ_name and idx < len(brd.BENCH_SLOTS):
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
            if not champ_name:
                continue
            observed_counts[champ_name] = observed_counts.get(champ_name, 0) + 1

        for unit in snapshot.board_units:
            if not unit.name:
                continue
            observed_counts[unit.name] = observed_counts.get(unit.name, 0) + 1

        for champ_name, count in observed_counts.items():
            self.copies_owned[champ_name] = max(self.copies_owned.get(champ_name, 0), count)

    def _carry_completed(self) -> bool:
        carry = self.comp.get("carry", "")
        if not carry:
            return False
        return self.copies_owned.get(carry, 0) >= 9


# Module public API
__all__ = [
    "GameStateMachine",
]
