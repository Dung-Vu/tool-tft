"""
Shared TFT item component and recipe metadata.
"""

from __future__ import annotations

import json
import os
import time


ITEM_COMPONENTS = [
    "BFSword",
    "RecurveBow",
    "NeedlesslyLargeRod",
    "Tear",
    "ChainVest",
    "NegatronCloak",
    "GiantsBelt",
    "SparringGloves",
    "Spatula",
    "FryingPan",
]

ITEM_NAME_ALIASES = {
    "BFSword": "BFSword",
    "Rod": "NeedlesslyLargeRod",
    "Gloves": "SparringGloves",
    "Belt": "GiantsBelt",
    "Cloak": "NegatronCloak",
    "Vest": "ChainVest",
    "Bow": "RecurveBow",
    "Deathcap": "RabadonsDeathcap",
    "Rabadon": "RabadonsDeathcap",
    "Warmog": "WarmogsArmor",
    "RFC": "RapidFirecannon",
    "IE": "InfinityEdge",
}

ITEM_RECIPES = {
    # AD / Attack
    frozenset(("BFSword", "RecurveBow")): "GiantSlayer",
    frozenset(("BFSword", "SparringGloves")): "InfinityEdge",
    frozenset(("BFSword", "ChainVest")): "GuardianAngel",
    frozenset(("BFSword", "NeedlesslyLargeRod")): "HextechGunblade",
    frozenset(("BFSword", "Tear")): "SpearOfShojin",
    frozenset(("BFSword",)): "Deathblade",
    # Bow
    frozenset(("RecurveBow", "SparringGloves")): "LastWhisper",
    frozenset(("RecurveBow", "Tear")): "RunaansHurricane",
    frozenset(("RecurveBow",)): "RapidFirecannon",
    # AP
    frozenset(("NeedlesslyLargeRod", "Tear")): "ArchangelsStaff",
    frozenset(("NeedlesslyLargeRod", "RecurveBow")): "GuinsoosRageblade",
    frozenset(("NeedlesslyLargeRod", "NegatronCloak")): "IonicSpark",
    frozenset(("NeedlesslyLargeRod", "GiantsBelt")): "Morellonomicon",
    frozenset(("NeedlesslyLargeRod", "SparringGloves")): "JeweledGauntlet",
    frozenset(("NeedlesslyLargeRod",)): "RabadonsDeathcap",
    # Tank
    frozenset(("ChainVest", "GiantsBelt")): "SunfireCape",
    frozenset(("ChainVest", "NegatronCloak")): "GargoyleStoneplate",
    frozenset(("GiantsBelt", "NegatronCloak")): "Zephyr",
    frozenset(("GiantsBelt", "Tear")): "Redemption",
    frozenset(("GiantsBelt",)): "WarmogsArmor",
    # Support
    frozenset(("Tear", "SparringGloves")): "Zeke",
    frozenset(("Tear", "NegatronCloak")): "ShroudOfStillness",
}

ITEM_TEMPLATE_MANIFEST_FILENAME = "manifest.json"


def normalize_item_name(item_name: str | None) -> str:
    """Normalize filenames and OCR labels into a canonical item token."""
    if not item_name:
        return ""
    compact = "".join(character for character in str(item_name) if character.isalnum())
    return ITEM_NAME_ALIASES.get(compact, compact)


ITEM_RESULT_TO_COMPONENTS = {
    normalize_item_name(result_item): tuple(sorted(recipe_components))
    for recipe_components, result_item in ITEM_RECIPES.items()
}


def get_missing_item_templates(item_names: list[str] | set[str]) -> list[str]:
    """Return canonical component template names that are still missing."""
    normalized_names = {normalize_item_name(item_name) for item_name in item_names}
    return [item_name for item_name in ITEM_COMPONENTS if item_name not in normalized_names]


def get_item_recipe_components(item_name: str | None) -> tuple[str, str] | None:
    """Return the 2 component names needed to build a completed item."""
    if not item_name:
        return None
    return ITEM_RESULT_TO_COMPONENTS.get(normalize_item_name(item_name))


def get_component_targets(item_names: list[str] | tuple[str, ...] | set[str]) -> dict[str, int]:
    """Convert desired full items into weighted component targets."""
    targets: dict[str, int] = {}
    for item_name in item_names:
        recipe_components = get_item_recipe_components(item_name)
        if not recipe_components:
            continue
        for component_name in recipe_components:
            targets[component_name] = targets.get(component_name, 0) + 1
    return targets


def build_item_template_manifest(item_names: list[str] | tuple[str, ...] | set[str]) -> dict[str, object]:
    """Build a coverage manifest for the current item component template folder."""
    normalized_names = sorted(
        {
            normalized_name
            for normalized_name in (normalize_item_name(item_name) for item_name in item_names)
            if normalized_name in ITEM_COMPONENTS
        }
    )
    missing_templates = get_missing_item_templates(normalized_names)
    coverage_ratio = 0.0 if not ITEM_COMPONENTS else round(len(normalized_names) / len(ITEM_COMPONENTS), 3)

    return {
        "updated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "captured_templates": normalized_names,
        "coverage_count": len(normalized_names),
        "coverage_ratio": coverage_ratio,
        "missing_templates": missing_templates,
    }


def write_item_template_manifest(directory_path: str, item_names: list[str] | tuple[str, ...] | set[str]) -> str:
    """Persist a manifest.json coverage summary beside item templates."""
    manifest = build_item_template_manifest(item_names)
    manifest_path = os.path.join(directory_path, ITEM_TEMPLATE_MANIFEST_FILENAME)
    with open(manifest_path, "w", encoding="utf-8") as handle:
        json.dump(manifest, handle, indent=2, ensure_ascii=False)
    return manifest_path


# Module public API
__all__ = [
    "ITEM_COMPONENTS",
    "ITEM_NAME_ALIASES",
    "ITEM_RECIPES",
    "ITEM_RESULT_TO_COMPONENTS",
    "normalize_item_name",
    "get_missing_item_templates",
    "get_item_recipe_components",
    "get_component_targets",
    "build_item_template_manifest",
    "write_item_template_manifest",
]