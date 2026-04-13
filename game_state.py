"""
TFT Bot — Game State Machine (V3)

Manages shopping, positioning, and combat with gold awareness.
"""

import time
from enum import Enum

import vision
import input_handler as inp
import board as brd
import config


class GamePhase(Enum):
    IDLE = "idle"
    SHOPPING = "shopping"
    POSITIONING = "positioning"
    COMBAT = "combat"


class GameStateMachine:
    """
    Core state machine driving the TFT bot.

    Flow per round:
    1. SHOPPING — Scan shop, check gold, buy wanted champions
    2. POSITIONING — Place champions on board per config
    3. COMBAT — Wait for round to end
    """

    def __init__(self, comp: dict, champion_templates: dict):
        self.comp = comp
        self.champion_templates = champion_templates
        self.phase = GamePhase.IDLE
        self.buy_priority = config.get_buy_priority(comp)
        self.bench_champions: list[str] = []
        self.board_champions: dict[str, tuple] = {}  # name -> (row, col)
        self.round_count = 0
        self.gold = 0  # Tracked via vision (not always accurate)
        self.copies_owned: dict[str, int] = {}  # name -> count (for star tracking)

        print(f"  Comp loaded: {comp['name']}")
        print(f"  Buy priority: {self.buy_priority}")

    def update(self, screenshot) -> None:
        """Called every tick by the main loop."""
        if self.phase == GamePhase.IDLE:
            self._handle_idle(screenshot)
        elif self.phase == GamePhase.SHOPPING:
            self._handle_shopping(screenshot)
        elif self.phase == GamePhase.POSITIONING:
            self._handle_positioning()
        elif self.phase == GamePhase.COMBAT:
            self._handle_combat()

    def start_round(self) -> None:
        """Transition to shopping phase."""
        self.round_count += 1
        self.phase = GamePhase.SHOPPING
        print(f"\n  === Round {self.round_count} === SHOPPING ===")

    # ── Phase Handlers ──────────────────────────────────

    def _handle_idle(self, screenshot) -> None:
        """Waiting state."""
        pass

    def _handle_shopping(self, screenshot) -> None:
        """Scan shop and buy wanted champions with cost awareness."""
        # Read current gold
        self.gold = vision.read_gold(screenshot)
        if self.gold >= 0:
            print(f"  Gold: {self.gold}g")

        shop_contents = vision.read_shop(screenshot, self.champion_templates)

        # Also detect costs via color
        shop_costs = []
        for i in range(5):
            cost = vision.detect_slot_cost(screenshot, i)
            shop_costs.append(cost)

        # Log shop state
        shop_display = []
        for i in range(5):
            name = shop_contents[i] or "?"
            cost = shop_costs[i] or "?"
            shop_display.append(f"{name}({cost}g)")
        print(f"  Shop: {' | '.join(shop_display)}")

        bought_count = 0
        for slot_idx, champ_name in enumerate(shop_contents):
            if not champ_name:
                continue

            if not config.should_buy(champ_name, self.comp):
                continue

            # Check if we already have 3 copies (ready for 2-star, don't need more)
            current_copies = self.copies_owned.get(champ_name, 0)
            if current_copies >= 9:  # 9 = max for 3-star
                print(f"    Skip {champ_name} — already have {current_copies} copies")
                continue

            # Attempt to buy (click on shop slot)
            champ_cost = config.get_champion_cost(champ_name) or shop_costs[slot_idx]
            print(f"    Buying {champ_name} ({champ_cost}g) from slot {slot_idx}")

            slot_coords = brd.get_shop_slot_center(slot_idx)
            inp.click(slot_coords[0], slot_coords[1])
            self.bench_champions.append(champ_name)
            self.copies_owned[champ_name] = current_copies + 1
            bought_count += 1
            time.sleep(0.3)

        if bought_count > 0:
            print(f"    Bought {bought_count} champions. Bench: {self.bench_champions}")
        else:
            print(f"    No wanted champions in shop")

        # Transition to positioning
        self.phase = GamePhase.POSITIONING

    def _handle_positioning(self) -> None:
        """Place champions from bench onto the board."""
        board_positions = self.comp.get("board_positions", {})
        placed_count = 0

        for champ_name in list(self.bench_champions):
            if champ_name in board_positions and champ_name not in self.board_champions:
                target_pos = board_positions[champ_name]
                row, col = target_pos[0], target_pos[1]

                bench_idx = self.bench_champions.index(champ_name)
                if bench_idx >= len(brd.BENCH_SLOTS):
                    continue

                bench_coords = brd.get_bench_slot_center(bench_idx)
                board_coords = brd.get_board_hex_coords(row, col)

                print(f"    Placing {champ_name}: bench[{bench_idx}] -> board[{row},{col}]")
                inp.drag(bench_coords[0], bench_coords[1], board_coords[0], board_coords[1])

                self.board_champions[champ_name] = (row, col)
                self.bench_champions.remove(champ_name)
                placed_count += 1
                time.sleep(0.4)

        if placed_count > 0:
            print(f"    Placed {placed_count} champions on board")

        self.phase = GamePhase.COMBAT

    def _handle_combat(self) -> None:
        """Wait during combat."""
        pass

    def sell_from_bench(self, bench_idx: int) -> None:
        """Sell a champion from bench by dragging to shop area."""
        if bench_idx >= len(self.bench_champions):
            return

        champ_name = self.bench_champions[bench_idx]
        bench_coords = brd.get_bench_slot_center(bench_idx)

        # Drag to shop area to sell
        sell_x, sell_y = 960, 1045  # Centre of shop bar
        print(f"    Selling {champ_name} from bench[{bench_idx}]")
        inp.press_key("e")  # TFT sell hotkey

        self.bench_champions.pop(bench_idx)
        if champ_name in self.copies_owned:
            self.copies_owned[champ_name] = max(0, self.copies_owned[champ_name] - 1)

    def get_status(self) -> str:
        """Get a human-readable status string."""
        return (
            f"Phase: {self.phase.value} | "
            f"Round: {self.round_count} | "
            f"Bench: {len(self.bench_champions)} | "
            f"Board: {len(self.board_champions)}/{len(self.comp['champions'])} | "
            f"Copies: {dict(self.copies_owned)}"
        )
