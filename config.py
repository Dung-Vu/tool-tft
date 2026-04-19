"""
TFT Bot — Champion Database & Comp Configuration

Resolution: 1920x1080 (Borderless Windowed)
TFT Set 17 — Space Gods (patch 17.1+)
"""

import json
import os
import re

from item_data import ITEM_COMPONENTS, ITEM_RECIPES, normalize_item_name

# TFT Set 17 — Champion costs (Space Gods)
# Source: tftactics.gg/champions - Official Set 17 roster (patch 17.1+)
CHAMPION_COSTS = {
    # 1-cost
    "Aatrox": 1, "Briar": 1, "Caitlyn": 1, "ChoGath": 1,
    "Ezreal": 1, "Leona": 1, "Lissandra": 1, "Nasus": 1,
    "Poppy": 1, "RekSai": 1, "Talon": 1, "Teemo": 1, "TwistedFate": 1,
    "Veigar": 1,
    # 2-cost
    "Akali": 2, "BelVeth": 2, "Gnar": 2, "Gragas": 2,
    "Gwen": 2, "Jax": 2, "Jinx": 2, "Meepsie": 2,
    "Milio": 2, "Mordekaiser": 2, "Pantheon": 2, "Pyke": 2,
    "Zoe": 2,
    # 3-cost
    "Aurora": 3, "Diana": 3, "Fizz": 3, "Illaoi": 3,
    "KaiSa": 3, "Lulu": 3, "Maokai": 3, "MissFortune": 3,
    "Ornn": 3, "Rhaast": 3, "Samira": 3, "Urgot": 3,
    "Viktor": 3,
    # 4-cost
    "AurelionSol": 4, "Corki": 4, "Karma": 4, "Kindred": 4,
    "LeBlanc": 4, "MasterYi": 4, "Nami": 4, "Nunu": 4,
    "Rammus": 4, "Riven": 4, "TahmKench": 4, "Xayah": 4,
    # 5-cost
    "Bard": 5, "Blitzcrank": 5, "Fiora": 5, "Graves": 5,
    "Jhin": 5, "Morgana": 5, "Shen": 5, "Sona": 5,
    "Vex": 5, "Zed": 5,
}

NAME_ALIASES = {
    # Set 17 champion name aliases (apostrophes, spaces)
    "Kai'Sa": "KaiSa",
    "Kaisa": "KaiSa",
    "Rek'Sai": "RekSai",
    "Bel'Veth": "BelVeth",
    "Cho'Gath": "ChoGath",
    "Tahm Kench": "TahmKench",
    "Twisted Fate": "TwistedFate",
    "Miss Fortune": "MissFortune",
    "LeBlanc": "LeBlanc",
    # Item name aliases
    "Rabadon": "RabadonsDeathcap",
}

_NORMALIZED_ALIAS_MAP = {
    re.sub(r"[^A-Za-z0-9]", "", key): value
    for key, value in NAME_ALIASES.items()
}

DEFAULT_ECONOMY_CONFIG = {
    "strategy": "fast_8",
    "interest_floor": 50,
    "panic_hp": 35,
    "panic_hold_gold": 10,
    "panic_roll_gold": 16,
    "panic_roll_floor": 10,
    "roll_down_to": 50,
    "slow_roll_level": 7,
}

DEFAULT_POSITIONING_CONFIG = {
    "default_mode": "adaptive",
    "anti_assassin": True,
    "anti_shroud": True,
}

BUY_RULE_MODES = {"comp", "merge", "replace"}


def _validate_board_positions(board_positions: dict, comp_name: str) -> list[str]:
    """Validate board positions are within valid range (row 0-3, col 0-6)."""
    errors = []
    for champion, pos in board_positions.items():
        if not isinstance(pos, (list, tuple)) or len(pos) != 2:
            errors.append(f"{champion}: position must be [row, col]")
            continue
        row, col = pos
        if not (0 <= row <= 5) or not (0 <= col <= 6):
            errors.append(f"{champion}: position [{row}, {col}] out of range (row: 0-5, col: 0-6)")
    return errors


def _normalize_board_positions(board_positions: dict) -> dict:
    """Normalize board positions into tuples for consistency.

    Set 17 board uses rows 0-5 and cols 0-6. No legacy conversion needed.
    """
    normalized_positions: dict = {}

    for champion, pos in board_positions.items():
        if not isinstance(pos, (list, tuple)) or len(pos) != 2:
            normalized_positions[champion] = pos
            continue

        row = int(pos[0])
        col = int(pos[1])
        normalized_positions[champion] = (row, col)

    return normalized_positions


def _validate_item_priority(item_priority: dict, comp_name: str) -> list[str]:
    """Validate item priority items exist in ITEM_RECIPES or ITEM_COMPONENTS."""
    errors = []
    valid_items = set(ITEM_RECIPES.values()) | set(ITEM_COMPONENTS)
    for champion, items in item_priority.items():
        for item in items:
            normalized = normalize_item_name(item)
            if normalized and normalized not in valid_items:
                errors.append(f"{champion}: unknown item '{item}'")
    return errors


def _validate_level_targets(level_targets: dict, comp_name: str) -> list[str]:
    """Validate level targets have valid stage keys and level values."""
    errors = []
    for stage, level in level_targets.items():
        if not stage.startswith("stage_"):
            errors.append(f"Invalid stage key '{stage}' - should be 'stage_X'")
        if not (1 <= level <= 10):
            errors.append(f"Stage {stage}: level {level} out of range (1-10)")
    return errors


def _infer_opener_units(champions: list[str]) -> list[str]:
    ranked_units = []
    for index, champion_name in enumerate(champions):
        normalized_name = normalize_champion_name(champion_name)
        ranked_units.append((CHAMPION_COSTS.get(normalized_name, 99), index, normalized_name))

    ranked_units.sort(key=lambda item: (item[0], item[1]))
    return [champion_name for _cost, _index, champion_name in ranked_units[:4]]


def normalize_champion_name(name: str | None) -> str:
    """Convert UI, config, and asset names into a single canonical champion key."""
    if not name:
        return ""

    raw_name = str(name).strip()
    compact = re.sub(r"[^A-Za-z0-9]", "", raw_name)
    if compact in _NORMALIZED_ALIAS_MAP:
        return _NORMALIZED_ALIAS_MAP[compact]
    return compact


def _normalize_champion_list(names: list[str] | tuple[str, ...] | None) -> list[str]:
    if not names:
        return []

    normalized: list[str] = []
    for name in names:
        champion_name = normalize_champion_name(name)
        if champion_name and champion_name not in normalized:
            normalized.append(champion_name)
    return normalized


def load_comp(filepath: str) -> dict:
    """
    Load a comp configuration from a JSON file.

    Expected JSON format:
    {
        "name": "Comp Name",
        "champions": ["Poppy", "Ziggs", "Lulu", ...],
        "carry": "Poppy",
        "board_positions": {
            "Poppy": [3, 0],
            "Ziggs": [0, 3]
        },
        "level_targets": {
            "stage_2": 4,
            "stage_3": 6,
            "stage_4": 7,
            "stage_5": 8
        },
        "reroll_at_level": 5,
        "notes": "Slow roll at 5 for 3-star Poppy"
    }
    """
    if not os.path.exists(filepath):
        raise FileNotFoundError(f"Comp config not found: {filepath}")

    with open(filepath, "r", encoding="utf-8") as f:
        comp = json.load(f)

    # Validate required fields
    required = ["name", "champions", "board_positions"]
    for field in required:
        if field not in comp:
            raise ValueError(f"Missing required field '{field}' in comp config")

    comp["board_positions"] = _normalize_board_positions(comp.get("board_positions", {}))

    # Validate board positions
    position_errors = _validate_board_positions(comp.get("board_positions", {}), comp.get("name", "Unknown"))
    if position_errors:
        raise ValueError(f"Invalid board positions in {comp['name']}: {'; '.join(position_errors)}")

    # Validate level targets
    level_errors = _validate_level_targets(comp.get("level_targets", {}), comp.get("name", "Unknown"))
    if level_errors:
        raise ValueError(f"Invalid level targets in {comp['name']}: {'; '.join(level_errors)}")

    # Validate item priority
    item_errors = _validate_item_priority(comp.get("item_priority", {}), comp.get("name", "Unknown"))
    if item_errors:
        raise ValueError(f"Invalid item priority in {comp['name']}: {'; '.join(item_errors)}")

    comp["champions"] = [normalize_champion_name(champion) for champion in comp["champions"]]
    comp["carry"] = normalize_champion_name(comp.get("carry", ""))
    comp["board_positions"] = {
        normalize_champion_name(champion): tuple(position)
        for champion, position in comp["board_positions"].items()
    }
    comp["level_targets"] = {
        str(key): int(value)
        for key, value in comp.get("level_targets", {}).items()
    }
    economy_config = dict(DEFAULT_ECONOMY_CONFIG)
    economy_config.update(comp.get("economy", {}))
    comp["economy"] = economy_config

    positioning_config = dict(DEFAULT_POSITIONING_CONFIG)
    positioning_config.update(comp.get("positioning", {}))
    comp["positioning"] = positioning_config

    comp["item_priority"] = {
        normalize_champion_name(champion): list(items)
        for champion, items in comp.get("item_priority", {}).items()
    }
    comp["carousel_priority"] = list(comp.get("carousel_priority", []))
    comp["opener_units"] = [
        normalize_champion_name(champion)
        for champion in comp.get("opener_units", _infer_opener_units(comp["champions"]))
    ]
    comp["min_pivot_stage"] = str(comp.get("min_pivot_stage", ""))
    comp["max_pivot_stage"] = str(comp.get("max_pivot_stage", ""))
    comp["tier"] = str(comp.get("tier", "B")).upper()

    return comp


def load_buy_rules(filepath: str) -> dict:
    """Load and validate external buy-rules JSON."""
    if not os.path.exists(filepath):
        raise FileNotFoundError(f"Buy rules file not found: {filepath}")

    with open(filepath, "r", encoding="utf-8") as f:
        rules = json.load(f)

    if not isinstance(rules, dict):
        raise ValueError("Buy rules must be a JSON object")

    mode = str(rules.get("mode", "comp")).lower()
    if mode not in BUY_RULE_MODES:
        raise ValueError(f"Invalid buy rules mode '{mode}'. Expected one of: {', '.join(sorted(BUY_RULE_MODES))}")

    return {
        "mode": mode,
        "champions": _normalize_champion_list(rules.get("champions", [])),
        "exclude": _normalize_champion_list(rules.get("exclude", [])),
        "priority": _normalize_champion_list(rules.get("priority", [])),
    }


def resolve_buy_targets(comp: dict, buy_rules: dict | None = None) -> tuple[list[str], set[str]]:
    """Resolve active buy priority and buy target set.

    MANUAL-ONLY MODE (default):
    - If buy_rules provided, only use champions from buy_rules (ignore comp)
    - If no buy_rules, use comp champions as fallback

    Modes:
    - "replace": Only use buy_rules champions (MANUAL mode - recommended)
    - "merge": Combine comp + buy_rules (for extending comp)
    - "comp": Only use comp champions (ignore buy_rules)
    """
    # Default to manual mode if buy_rules exists
    if buy_rules:
        mode = str(buy_rules.get("mode", "replace")).lower()  # Default to "replace" for manual control
        manual_champions = _normalize_champion_list(buy_rules.get("champions", []))
        excluded_targets = set(_normalize_champion_list(buy_rules.get("exclude", [])))
        priority_override = _normalize_champion_list(buy_rules.get("priority", []))

        if mode == "replace":
            # MANUAL MODE: Only use user-configured champions (ignore comp)
            targets = set(manual_champions)
        elif mode == "merge":
            # Combine comp + manual (for extending comp)
            comp_targets = set(comp.get("champions", []))
            targets = set(comp_targets) | set(manual_champions)
        else:
            # "comp" mode: Only use comp champions
            targets = set(comp.get("champions", []))
    else:
        # No buy_rules: fallback to comp champions
        targets = set(comp.get("champions", []))
        excluded_targets = set()
        priority_override = []

    targets -= excluded_targets

    # Build priority list (order matters!)
    priority: list[str] = []

    # First: priority override from buy_rules (highest priority)
    for champion_name in priority_override:
        if champion_name in targets and champion_name not in priority:
            priority.append(champion_name)

    # Then: manual champions (in user's order) - for replace and merge modes
    if buy_rules:
        if mode in {"replace", "merge"}:
            for champion_name in manual_champions:
                if champion_name in targets and champion_name not in priority:
                    priority.append(champion_name)

        # Then: comp champions (in comp's order) - for merge and comp modes
        if mode in {"merge", "comp"}:
            comp_priority = get_buy_priority(comp)
            for champion_name in comp_priority:
                if champion_name in targets and champion_name not in priority:
                    priority.append(champion_name)
    else:
        # No buy_rules: use comp priority
        comp_priority = get_buy_priority(comp)
        for champion_name in comp_priority:
            if champion_name in targets and champion_name not in priority:
                priority.append(champion_name)

    # Finally: remaining targets (alphabetically)
    for champion_name in sorted(targets):
        if champion_name not in priority:
            priority.append(champion_name)

    return priority, targets


def load_comp_library(folderpath: str = "comps") -> list[dict]:
    """Load every comp JSON in a folder for multi-comp selection."""
    if not os.path.isdir(folderpath):
        return []

    comps: list[dict] = []
    for filename in sorted(os.listdir(folderpath)):
        lower_name = filename.lower()
        if not lower_name.endswith(".json"):
            continue

        if "template" in lower_name or "buy_rules" in lower_name:
            continue

        filepath = os.path.join(folderpath, filename)
        try:
            comp = load_comp(filepath)
        except (FileNotFoundError, ValueError) as exc:
            print(f"  Skipping comp {filename}: {exc}")
            continue

        missing_costs = [champion for champion in comp["champions"] if get_champion_cost(champion) <= 0]
        if missing_costs:
            print(
                f"  Skipping comp {filename}: unsupported champions for current data set: "
                f"{', '.join(missing_costs)}"
            )
            continue

        comps.append(comp)

    return comps


def get_buy_priority(comp: dict) -> list[str]:
    """
    Return champion names sorted by buy priority.
    Carry champion comes first, then the rest in listed order.
    """
    carry = normalize_champion_name(comp.get("carry", ""))
    champs = [normalize_champion_name(champion) for champion in comp["champions"]]
    priority = []

    if carry and carry in champs:
        priority.append(carry)

    for c in champs:
        if c not in priority:
            priority.append(c)

    return priority


def should_buy(champion_name: str, comp: dict) -> bool:
    """Check if a champion is in the active comp's wanted list."""
    return normalize_champion_name(champion_name) in comp["champions"]


def get_champion_cost(champion_name: str) -> int:
    """Get the gold cost of a champion. Returns 0 if unknown."""
    return CHAMPION_COSTS.get(normalize_champion_name(champion_name), 0)


def get_target_level(comp: dict, stage: str) -> int:
    """Resolve the desired level for a given stage string."""
    if not stage:
        return -1

    level_targets = comp.get("level_targets", {})
    if stage in level_targets:
        return int(level_targets[stage])

    stage_major = stage.split("-", 1)[0]
    return int(level_targets.get(f"stage_{stage_major}", -1))


# Module public API
__all__ = [
    "CHAMPION_COSTS",
    "NAME_ALIASES",
    "DEFAULT_ECONOMY_CONFIG",
    "DEFAULT_POSITIONING_CONFIG",
    "BUY_RULE_MODES",
    "normalize_champion_name",
    "load_comp",
    "load_buy_rules",
    "load_comp_library",
    "resolve_buy_targets",
    "get_buy_priority",
    "should_buy",
    "get_champion_cost",
    "get_target_level",
]
