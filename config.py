"""
TFT Bot — Champion Database & Comp Configuration

Resolution: 1920x1080 (Borderless Windowed)
TFT Set 16 — Full Champion Pool
"""

import json
import os

# TFT Set 16 — Champion costs (source: mobalytics.gg April 2026)
CHAMPION_COSTS = {
    # 1-cost
    "Anivia": 1, "Blitzcrank": 1, "Briar": 1, "Caitlyn": 1,
    "Illaoi": 1, "JarvanIV": 1, "Jhin": 1, "KogMaw": 1,
    "Lulu": 1, "Qiyana": 1, "Rumble": 1, "Shen": 1,
    "Sona": 1, "Viego": 1,
    # 2-cost
    "Aphelios": 2, "Ashe": 2, "Bard": 2, "ChoGath": 2,
    "Ekko": 2, "Graves": 2, "Neeko": 2, "Orianna": 2,
    "Poppy": 2, "RekSai": 2, "Sion": 2, "Teemo": 2,
    "Tristana": 2, "Tryndamere": 2, "TwistedFate": 2,
    "Vi": 2, "XinZhao": 2, "Yasuo": 2, "Yorick": 2,
    # 3-cost
    "Ahri": 3, "Darius": 3, "Draven": 3, "DrMundo": 3,
    "Gangplank": 3, "Gwen": 3, "Jinx": 3, "Kennen": 3,
    "KobukoYuumi": 3, "LeBlanc": 3, "Leona": 3, "Loris": 3,
    "Malzahar": 3, "Milio": 3, "Nautilus": 3, "Sejuani": 3,
    "Vayne": 3, "Zoe": 3,
    # 4-cost
    "Ambessa": 4, "BelVeth": 4, "Braum": 4, "Diana": 4,
    "Fizz": 4, "Garen": 4, "KaiSa": 4, "Kalista": 4,
    "Lissandra": 4, "Lux": 4, "MissFortune": 4, "Nasus": 4,
    "Nidalee": 4, "Renekton": 4, "RiftHerald": 4, "Seraphine": 4,
    "Singed": 4, "Skarner": 4, "Swain": 4, "Taric": 4,
    "Veigar": 4, "Warwick": 4, "Wukong": 4, "Yone": 4,
    "Yunara": 4,
    # 5-cost
    "Aatrox": 5, "Annie": 5, "Azir": 5, "Fiddlesticks": 5,
    "Galio": 5, "Kindred": 5, "LucianSenna": 5, "Mel": 5,
    "Ornn": 5, "Sett": 5, "Shyvana": 5, "TahmKench": 5,
    "THex": 5, "Thresh": 5, "Volibear": 5, "Xerath": 5,
    "Ziggs": 5, "Zilean": 5,
    # 7-cost (Legendaries / Anomalies)
    "AurelionSol": 7, "BaronNashor": 7, "Brock": 7,
    "Ryze": 7, "Sylas": 7, "Tibbers": 7, "Zaahen": 7,
}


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

    return comp


def get_buy_priority(comp: dict) -> list[str]:
    """
    Return champion names sorted by buy priority.
    Carry champion comes first, then the rest in listed order.
    """
    carry = comp.get("carry", "")
    champs = comp["champions"]
    priority = []

    if carry and carry in champs:
        priority.append(carry)

    for c in champs:
        if c not in priority:
            priority.append(c)

    return priority


def should_buy(champion_name: str, comp: dict) -> bool:
    """Check if a champion is in the active comp's wanted list."""
    return champion_name in comp["champions"]


def get_champion_cost(champion_name: str) -> int:
    """Get the gold cost of a champion. Returns 0 if unknown."""
    return CHAMPION_COSTS.get(champion_name, 0)
