"""
TFT Bot — Game State Machine (Core Version)

Drives automatic planning-round execution: economy, shopping, positioning.
"""

from __future__ import annotations

import logging
import time

import board as brd
import config
import input_handler as inp
from bot_types import EconomyPlan, GamePhase, PositioningPlan, UISnapshot
from strategy import EconomyEngine, ItemManager, MultiCompBrain, PositioningAI

logger = logging.getLogger(__name__)


class GameStateMachine:
    """Core state machine driving the TFT bot."""

    def __init__(
        self,
        comp: dict,
        champion_templates: dict,
        comp_library: list[dict] | None = None,
    ):
        self.comp = comp
        self.comp_library = comp_library or [comp]
        self.champion_templates = champion_templates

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

        self.economy = EconomyEngine(comp)
        self.item_manager = ItemManager(comp)
        self.positioning_ai = PositioningAI(comp)
        self.comp_brain = MultiCompBrain(self.comp_library)
        self.last_economy_plan = EconomyPlan()
        self.last_positioning_plan = PositioningPlan()
        self.last_item_recommendations = []
        self.configure_buy_rules(None)

        # Minimal logging for manual mode
        logger.info(f"  Buy targets: {self.buy_priority}")

    def sync_comp(self, comp: dict) -> None:
        """Update subsystems when the active comp changes."""
        self.comp = comp
        self.position_priority = config.get_buy_priority(comp)
        self.economy.sync_comp(comp)
        self.item_manager.sync_comp(comp)
        self.positioning_ai.sync_comp(comp)
        self.configure_buy_rules(self.buy_rules)

    def configure_buy_rules(self, buy_rules: dict | None) -> None:
        """Apply external buy-rules for MANUAL champion buying."""
        self.buy_rules = buy_rules
        self.buy_priority, self.buy_targets = config.resolve_buy_targets(self.comp, buy_rules)

    def observe(self, snapshot: UISnapshot) -> bool:
        """Ingest the latest UI snapshot and return True if a new planning round began."""
        previous_phase = self.phase
        self.last_snapshot = snapshot
        self.phase = snapshot.phase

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
        has_economy_signal = snapshot.gold >= 0 and snapshot.level > 0
        has_shop_signal = any(snapshot.shop)
        planning_transition = snapshot.is_planning() and previous_phase not in {
            GamePhase.PLANNING,
            GamePhase.SHOPPING,
            GamePhase.POSITIONING,
        }
        signal_ok = has_round_signal or has_economy_signal or has_shop_signal or planning_transition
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
            self.economy.observe_round(snapshot)
            new_round = True

        return new_round

    def play_round(self, snapshot: UISnapshot, capture_callback, auto_positioning: bool = True) -> list[str | None]:
        """Execute one full planning phase: economy, shopping, and optional positioning."""
        if not snapshot.in_game:
            return [None] * 5

        self.last_economy_plan = self.economy.build_plan(snapshot, self.copies_owned)

        latest_snapshot, latest_shop, bought_units = self._execute_shop_cycle(snapshot, capture_callback)

        # Positioning (only if enabled)
        if auto_positioning:
            self.last_positioning_plan = self.positioning_ai.build_plan(latest_snapshot)
            self._handle_positioning(latest_snapshot)

        self.phase = GamePhase.COMBAT

        return latest_shop

    def run_realtime_shop_tick(self, snapshot: UISnapshot) -> None:
        """Run a lightweight buy tick during planning for more responsive shopping."""
        if not snapshot.in_game or not snapshot.is_planning():
            return
        if not any(snapshot.shop):
            return

        self.observe(snapshot)
        self.last_economy_plan = self.economy.build_plan(snapshot, self.copies_owned)
        current_gold = snapshot.gold if snapshot.gold >= 0 else self.gold
        self._buy_from_shop(snapshot, current_gold)

    def report_game_end(self, result: str, placement: int | None = None) -> None:
        """Clear action log for next game."""
        if inp.is_dry_run():
            inp.clear_action_log()

    def sell_from_bench(self, bench_idx: int) -> None:
        """Sell a champion from bench."""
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
        if bench_idx < len(self.bench_slots):
            self.bench_slots[bench_idx] = None
        if champ_name in self.copies_owned:
            self.copies_owned[champ_name] = max(0, self.copies_owned[champ_name] - 1)
        self.bench_champions = [champion for champion in self.bench_slots if champion]

    def get_status(self) -> str:
        """Get human-readable status."""
        stage = self.last_snapshot.stage or "?"
        hp = self.last_snapshot.hp if self.last_snapshot.hp >= 0 else "?"
        level = self.last_snapshot.level if self.last_snapshot.level >= 0 else "?"
        carry = self.comp.get("carry", "")
        return (
            f"Phase: {self.phase.value} | Stage: {stage} | Round: {self.round_count} | "
            f"HP: {hp} | Level: {level} | Bench: {sum(1 for champion in self.bench_slots if champion)} | "
            f"Board: {len(self.board_occupied_positions)} | Carry copies: {self.copies_owned.get(carry, 0)}"
        )

    def _execute_shop_cycle(self, snapshot: UISnapshot, capture_callback):
        current_gold = snapshot.gold if snapshot.gold >= 0 else self.gold
        latest_shop = snapshot.shop
        bought_units: list[str] = []
        working_snapshot = snapshot

        # Capture fresh snapshot before initial buys (ensures shop is current!)
        _fresh_screen, fresh_snapshot = capture_callback()
        self.observe(fresh_snapshot)
        working_snapshot = fresh_snapshot
        latest_shop = fresh_snapshot.shop

        # Initial buys with fresh snapshot
        initial_buys, current_gold = self._buy_from_shop(working_snapshot, current_gold)
        bought_units.extend(initial_buys)

        # Buy XP (reduced delay: 0.35 → 0.10 for faster XP purchase)
        for _ in range(self.last_economy_plan.buy_xp_presses):
            if current_gold < 4:
                break
            logger.info("    Buying XP")
            inp.buy_xp()
            current_gold -= 4
            time.sleep(0.10)

        # Rerolls (reduced delay: 0.45 → 0.20 for faster reroll)
        reroll_budget = min(self.last_economy_plan.reroll_budget, current_gold)
        max_rerolls = min(8, reroll_budget // 2)
        for reroll_index in range(max_rerolls):
            if current_gold < 2 or reroll_budget < 2:
                break
            if (
                not self._bench_has_space(working_snapshot)
                and not self._board_has_space(working_snapshot)
                and not any(self._would_upgrade_on_buy(count) for count in self.copies_owned.values())
            ):
                logger.info("    Bench+board full with no near-upgrades, stopping rerolls")
                break

            logger.info(f"    Reroll #{reroll_index + 1}")
            inp.refresh_shop()
            current_gold -= 2
            reroll_budget -= 2
            time.sleep(0.20)  # Reduced for faster reroll cycle

            _reroll_screen, reroll_snapshot = capture_callback()
            self.observe(reroll_snapshot)
            working_snapshot = reroll_snapshot
            latest_shop = reroll_snapshot.shop

            reroll_buys, current_gold = self._buy_from_shop(reroll_snapshot, current_gold)
            bought_units.extend(reroll_buys)

            if self._carry_completed():
                logger.info("    Carry completed, stopping rerolls")
                break

        _final_screen, final_snapshot = capture_callback()
        self.observe(final_snapshot)
        latest_shop = final_snapshot.shop

        return final_snapshot, latest_shop, bought_units

    def _buy_from_shop(self, snapshot: UISnapshot, current_gold: int) -> tuple[list[str], int]:
        bought_units: list[str] = []
        gold_unreliable = snapshot.gold < 0 and current_gold <= 0
        target_seen = 0

        if not any(snapshot.shop):
            return bought_units, current_gold

        for slot_idx, champ_name in enumerate(snapshot.shop):
            if not champ_name:
                continue
            champion_name = self._normalize_name(champ_name)
            if not champion_name:
                continue
            if champion_name not in self.buy_targets:
                continue
            target_seen += 1

            current_copies = self.copies_owned.get(champion_name, 0)
            buy_cap = self._carry_target_copies() if champion_name == self.comp.get("carry") else 9
            if current_copies >= buy_cap:
                continue

            if champion_name not in self.buy_priority:
                priority_rank = len(self.buy_priority) + 1
            else:
                priority_rank = self.buy_priority.index(champion_name)

            slot_cost = snapshot.shop_costs[slot_idx] if slot_idx < len(snapshot.shop_costs) else 0
            config_cost = config.get_champion_cost(champion_name)
            champ_cost = slot_cost if slot_cost > 0 else config_cost
            if champ_cost <= 0:
                logger.warning(f"    Skipping {champion_name}: unknown cost")
                continue

            if gold_unreliable:
                # Opportunistic mode: use config_cost if slot_cost unavailable
                if slot_cost <= 0:
                    if config_cost > 0:
                        slot_cost = config_cost  # Fallback to known config cost
                        champ_cost = config_cost  # Update champ_cost too
                    else:
                        continue
                if config_cost > 0 and slot_cost != config_cost:
                    continue

            if not gold_unreliable:
                if not self.economy.should_buy_unit(
                    champion_name,
                    champ_cost,
                    current_gold,
                    priority_rank,
                    current_copies,
                    self.last_economy_plan,
                ):
                    continue

            bench_idx = self._find_empty_bench_slot(snapshot)
            if bench_idx is None and not (self._board_has_space(snapshot) or self._would_upgrade_on_buy(current_copies)):
                continue

            slot_coords = brd.get_shop_slot_center(slot_idx)
            inp.click(slot_coords[0], slot_coords[1])
            time.sleep(0.08)  # Minimal delay for reliable buy

            if not gold_unreliable:
                current_gold -= champ_cost
            self.copies_owned[champion_name] = current_copies + 1
            bought_units.append(champion_name)
            if bench_idx is not None:
                if bench_idx < len(snapshot.bench):
                    snapshot.bench[bench_idx] = champion_name
                if bench_idx < len(self.bench_slots):
                    self.bench_slots[bench_idx] = champion_name
                self.bench_champions = [champion for champion in self.bench_slots if champion]

        return bought_units, current_gold

    # REMOVED: _handle_item_management - Item combine not needed for core functionality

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

            # Reposition existing unit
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
                        time.sleep(0.12)  # Minimal delay for smooth drag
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
                time.sleep(0.12)  # Minimal delay for smooth drag
                continue

            if champ_name in current_board:
                continue

            if target_pos in occupied_positions:
                continue

            # Place from bench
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
            time.sleep(0.12)  # Minimal delay for smooth drag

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

    def _carry_completed(self) -> bool:
        carry = self.comp.get("carry", "")
        if not carry:
            return False
        return self.copies_owned.get(carry, 0) >= self._carry_target_copies()

    @staticmethod
    def _normalize_name(name: str | None) -> str:
        return config.normalize_champion_name(name)

    @staticmethod
    def _would_upgrade_on_buy(copies_owned: int) -> bool:
        return (copies_owned + 1) in {3, 6, 9}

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

    def _carry_target_copies(self) -> int:
        comp_target = int(self.comp.get("carry_target_copies", 0) or 0)
        economy_target = int(self.comp.get("economy", {}).get("carry_target_copies", 0) or 0)
        explicit_target = max(comp_target, economy_target)
        if explicit_target > 0:
            return explicit_target

        carry = self.comp.get("carry", "")
        carry_cost = config.get_champion_cost(carry)
        strategy_name = str(self.comp.get("economy", {}).get("strategy", ""))
        reroll_level = int(self.comp.get("reroll_at_level", 0) or 0)
        if "slow_roll" in strategy_name or (reroll_level > 0 and reroll_level <= 6) or carry_cost <= 2:
            return 9
        return 3


__all__ = ["GameStateMachine"]
