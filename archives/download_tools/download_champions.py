"""
TFT Bot — Auto-download Champion Icons (Set 16 — Full Pool)

Downloads official champion icons from CommunityDragon CDN.
Complete Set 16 champion pool with correct Riot IDs.
"""

import os
import requests
from io import BytesIO
from PIL import Image

OUTPUT_DIR = "assets/champions"
CDN_BASE = "https://raw.communitydragon.org/latest/plugins/rcp-be-lol-game-data/global/default/v1/champion-icons"

# TFT Set 16 — FULL champion pool (name → Riot champion ID)
# Source: mobalytics.gg/tft/champions (April 2026)
TFT_SET16_CHAMPIONS = {
    # 1-cost
    "Anivia": 34,
    "Blitzcrank": 53,
    "Briar": 233,
    "Caitlyn": 51,
    "Illaoi": 420,
    "JarvanIV": 59,
    "Jhin": 202,
    "KogMaw": 96,
    "Lulu": 117,
    "Qiyana": 246,
    "Rumble": 68,
    "Shen": 98,
    "Sona": 37,
    "Viego": 234,
    # 2-cost
    "Aphelios": 523,
    "Ashe": 22,
    "ChoGath": 31,
    "Ekko": 245,
    "Graves": 104,
    "Neeko": 518,
    "Orianna": 61,
    "Poppy": 78,
    "RekSai": 421,
    "Sion": 14,
    "Teemo": 17,
    "Tristana": 18,
    "Tryndamere": 23,
    "TwistedFate": 4,
    "Vi": 254,
    "XinZhao": 5,
    "Yasuo": 157,
    "Yorick": 83,
    # 3-cost
    "Ahri": 103,
    "Darius": 122,
    "Draven": 119,
    "DrMundo": 36,
    "Gangplank": 41,
    "Gwen": 887,
    "Jinx": 222,
    "Kennen": 85,
    "KobukoYuumi": 350,  # Yuumi ID (Kobuko is TFT-only)
    "LeBlanc": 7,
    "Leona": 89,
    "Loris": 0,  # TFT-original champion (no LoL ID)
    "Malzahar": 90,
    "Milio": 902,
    "Nautilus": 111,
    "Sejuani": 113,
    "Vayne": 67,
    "Zoe": 142,
    # 4-cost
    "Ambessa": 799,
    "BelVeth": 200,
    "Braum": 201,
    "Diana": 131,
    "Fizz": 105,
    "Garen": 86,
    "KaiSa": 145,
    "Kalista": 429,
    "Lissandra": 127,
    "Lux": 99,
    "MissFortune": 21,
    "Nasus": 75,
    "Nidalee": 76,
    "Renekton": 58,
    "RiftHerald": 0,   # TFT-original
    "Seraphine": 147,
    "Singed": 27,
    "Skarner": 72,
    "Swain": 50,
    "Taric": 44,
    "Veigar": 45,
    "Warwick": 19,
    "Wukong": 62,
    "Yone": 777,
    "Yunara": 0,  # TFT-original
    # 5-cost
    "Aatrox": 266,
    "Annie": 1,
    "Azir": 268,
    "Fiddlesticks": 9,
    "Galio": 3,
    "Kindred": 203,
    "LucianSenna": 236,  # Lucian ID
    "Mel": 0,  # TFT-original (Arcane)
    "Ornn": 516,
    "Sett": 875,
    "Shyvana": 102,
    "TahmKench": 223,
    "THex": 0,  # TFT-original
    "Thresh": 412,
    "Volibear": 106,
    "Xerath": 101,
    "Zilean": 26,
    # 7-cost
    "AurelionSol": 136,
    "BaronNashor": 0,  # TFT-original
    "Brock": 0,  # TFT-original
    "Ryze": 13,
    "Sylas": 517,
    "Tibbers": 0,  # TFT-original
    "Zaahen": 0,  # TFT-original
    # 2-cost (Bard)
    "Bard": 432,
    # 5-cost (Ziggs)
    "Ziggs": 115,
}

TARGET_SIZE = (80, 80)


def download_icon(name, champion_id):
    """Download and save a single champion icon."""
    if champion_id == 0:
        return False  # TFT-original, no LoL icon available

    url = f"{CDN_BASE}/{champion_id}.png"
    try:
        response = requests.get(url, timeout=10)
        if response.status_code == 200:
            img = Image.open(BytesIO(response.content))
            img = img.resize(TARGET_SIZE, Image.Resampling.LANCZOS)
            if img.mode == "RGBA":
                background = Image.new("RGB", img.size, (0, 0, 0))
                background.paste(img, mask=img.split()[3])
                img = background
            filepath = os.path.join(OUTPUT_DIR, f"{name}.png")
            img.save(filepath)
            return True
        else:
            return False
    except Exception as e:
        print(f"  Error: {e}")
        return False


def main():
    print("=" * 60)
    print("TFT Set 16 Champion Icon Downloader")
    print("=" * 60)
    print(f"Total champions in Set 16: {len(TFT_SET16_CHAMPIONS)}")
    print()

    os.makedirs(OUTPUT_DIR, exist_ok=True)

    success = 0
    skipped_tft_only = 0
    failed = 0

    for name, champ_id in TFT_SET16_CHAMPIONS.items():
        filepath = os.path.join(OUTPUT_DIR, f"{name}.png")
        if os.path.exists(filepath):
            print(f"  [SKIP] {name} - already exists")
            success += 1
            continue

        if champ_id == 0:
            print(f"  [TFT-ONLY] {name} - no LoL icon (use capture_champions.py)")
            skipped_tft_only += 1
            continue

        print(f"  [DL] {name} (ID: {champ_id})...", end=" ")
        if download_icon(name, champ_id):
            print("OK")
            success += 1
        else:
            print("FAIL")
            failed += 1

    print()
    print("=" * 60)
    print(f"Results: {success} OK | {skipped_tft_only} TFT-only (need capture) | {failed} failed")
    print(f"Saved to: {os.path.abspath(OUTPUT_DIR)}")

    if skipped_tft_only > 0:
        print()
        print("TFT-original champions (no LoL icon):")
        print("  Use 'python capture_champions.py' to capture these from in-game")
        for name, cid in TFT_SET16_CHAMPIONS.items():
            if cid == 0:
                print(f"    - {name}")


if __name__ == "__main__":
    main()
