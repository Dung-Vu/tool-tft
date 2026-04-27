"""
TFT Bot — Auto-download base item component icons.

Downloads the 10 base TFT components from CommunityDragon metadata,
normalizes them to the bot's canonical filenames, and resizes them to fit
the in-game item bench crop used by vision.py.
"""

from __future__ import annotations

import os
from io import BytesIO

import requests
from PIL import Image

from item_data import ITEM_COMPONENTS, write_item_template_manifest


OUTPUT_DIR = os.path.join("assets", "items", "components")
ITEMS_JSON_URL = "https://raw.communitydragon.org/latest/plugins/rcp-be-lol-game-data/global/default/v1/tftitems.json"
RAW_ASSET_BASE = "https://raw.communitydragon.org/latest/plugins/rcp-be-lol-game-data/global/default"
TARGET_SIZE = (40, 40)

CANONICAL_NAME_TO_METADATA_NAME = {
    "BFSword": "B.F. Sword",
    "RecurveBow": "Recurve Bow",
    "NeedlesslyLargeRod": "Needlessly Large Rod",
    "Tear": "Tear of the Goddess",
    "ChainVest": "Chain Vest",
    "NegatronCloak": "Negatron Cloak",
    "GiantsBelt": "Giant's Belt",
    "SparringGloves": "Sparring Gloves",
    "Spatula": "Spatula",
    "FryingPan": "Frying Pan",
}


def _normalize_asset_path(raw_path: str) -> str:
    return raw_path.replace("/lol-game-data/assets/", "/").lower()


def _pick_item_entry(items: list[dict], wanted_name: str) -> dict | None:
    matches = [item for item in items if item.get("name") == wanted_name and item.get("squareIconPath")]
    if not matches:
        return None

    def sort_key(item: dict) -> tuple[int, int, str]:
        icon_path = str(item.get("squareIconPath", "")).lower()
        return (
            0 if "/icons/items/hexcore/" in icon_path else 1,
            0 if "tft_item_" in icon_path else 1,
            icon_path,
        )

    matches.sort(key=sort_key)
    return matches[0]


def _download_and_resize(icon_url: str, output_path: str) -> None:
    response = requests.get(icon_url, timeout=20)
    response.raise_for_status()

    image = Image.open(BytesIO(response.content)).convert("RGBA")
    image.thumbnail(TARGET_SIZE, Image.Resampling.LANCZOS)

    canvas = Image.new("RGBA", TARGET_SIZE, (0, 0, 0, 0))
    offset_x = (TARGET_SIZE[0] - image.size[0]) // 2
    offset_y = (TARGET_SIZE[1] - image.size[1]) // 2
    canvas.paste(image, (offset_x, offset_y), mask=image)
    canvas.save(output_path)


def _current_template_names() -> list[str]:
    return sorted(
        os.path.splitext(filename)[0]
        for filename in os.listdir(OUTPUT_DIR)
        if filename.lower().endswith(".png")
    )


def main() -> None:
    print("=" * 60)
    print("TFT Base Item Icon Downloader")
    print("=" * 60)

    os.makedirs(OUTPUT_DIR, exist_ok=True)
    items = requests.get(ITEMS_JSON_URL, timeout=20).json()

    downloaded_names: list[str] = []
    failed_names: list[str] = []

    for canonical_name in ITEM_COMPONENTS:
        wanted_name = CANONICAL_NAME_TO_METADATA_NAME[canonical_name]
        entry = _pick_item_entry(items, wanted_name)
        if entry is None:
            print(f"  [MISS] {canonical_name}: metadata not found")
            failed_names.append(canonical_name)
            continue

        raw_icon_path = str(entry.get("squareIconPath", ""))
        icon_url = RAW_ASSET_BASE + _normalize_asset_path(raw_icon_path)
        output_path = os.path.join(OUTPUT_DIR, f"{canonical_name}.png")

        try:
            _download_and_resize(icon_url, output_path)
            downloaded_names.append(canonical_name)
            print(f"  [OK] {canonical_name} <- {icon_url}")
        except Exception as exc:
            print(f"  [FAIL] {canonical_name}: {exc}")
            failed_names.append(canonical_name)

    manifest_path = write_item_template_manifest(OUTPUT_DIR, _current_template_names())
    print()
    print(f"Downloaded: {len(downloaded_names)}/{len(ITEM_COMPONENTS)}")
    print(f"Manifest: {manifest_path}")
    if failed_names:
        print(f"Failed: {failed_names}")


if __name__ == "__main__":
    main()