import json
import os
import tempfile
import unittest

import config


class BuyRulesTests(unittest.TestCase):
    def setUp(self) -> None:
        self.comp = {
            "name": "Test",
            "champions": ["KaiSa", "Jax", "Leona"],
            "carry": "KaiSa",
            "board_positions": {},
        }

    def test_load_buy_rules_normalizes_names(self) -> None:
        payload = {
            "mode": "merge",
            "champions": ["Kai'Sa", "Bel'Veth"],
            "exclude": ["Jax"],
            "priority": ["Bel'Veth", "KaiSa"],
        }
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as tmp:
            json.dump(payload, tmp)
            tmp_path = tmp.name

        try:
            rules = config.load_buy_rules(tmp_path)
        finally:
            os.unlink(tmp_path)

        self.assertEqual(rules["mode"], "merge")
        self.assertEqual(rules["champions"], ["KaiSa", "BelVeth"])
        self.assertEqual(rules["exclude"], ["Jax"])
        self.assertEqual(rules["priority"], ["BelVeth", "KaiSa"])

    def test_load_buy_rules_defaults_to_manual_replace_mode(self) -> None:
        payload = {
            "champions": ["Nami"],
        }
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as tmp:
            json.dump(payload, tmp)
            tmp_path = tmp.name

        try:
            rules = config.load_buy_rules(tmp_path)
        finally:
            os.unlink(tmp_path)

        self.assertEqual(rules["mode"], "replace")
        self.assertEqual(rules["champions"], ["Nami"])

    def test_load_buy_rules_accepts_comma_separated_champion_string(self) -> None:
        payload = {
            "champions": "nami, miss fortune",
        }
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as tmp:
            json.dump(payload, tmp)
            tmp_path = tmp.name

        try:
            rules = config.load_buy_rules(tmp_path)
        finally:
            os.unlink(tmp_path)

        self.assertEqual(rules["champions"], ["Nami", "MissFortune"])

    def test_resolve_buy_targets_merge_mode(self) -> None:
        rules = {
            "mode": "merge",
            "champions": ["BelVeth"],
            "exclude": ["Leona"],
            "priority": ["BelVeth"],
        }

        priority, targets = config.resolve_buy_targets(self.comp, rules)

        self.assertEqual(targets, {"KaiSa", "Jax", "BelVeth"})
        self.assertEqual(priority[:3], ["BelVeth", "KaiSa", "Jax"])

    def test_resolve_buy_targets_replace_mode(self) -> None:
        rules = {
            "mode": "replace",
            "champions": ["BelVeth", "KaiSa"],
            "exclude": ["KaiSa"],
            "priority": ["KaiSa", "BelVeth"],
        }

        priority, targets = config.resolve_buy_targets(self.comp, rules)

        self.assertEqual(targets, {"BelVeth"})
        self.assertEqual(priority, ["BelVeth"])


if __name__ == "__main__":
    unittest.main()
