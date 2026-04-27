"""
Tests for comp data loading and validation.
"""

import unittest

import config


class CompDataTests(unittest.TestCase):
    def test_load_comp_library(self) -> None:
        """Test that comp library loads without errors."""
        comp_library = config.load_comp_library("comps")
        self.assertGreater(len(comp_library), 0)

    def test_comp_has_required_fields(self) -> None:
        """Test that loaded comps have required fields."""
        comp_library = config.load_comp_library("comps")
        required_fields = ["name", "champions", "board_positions"]

        for comp in comp_library:
            for field in required_fields:
                self.assertIn(field, comp, f"Comp {comp.get('name')} missing {field}")

    def test_normalize_champion_name(self) -> None:
        """Test champion name normalization."""
        # Test common aliases
        self.assertEqual(config.normalize_champion_name("Kai'Sa"), "KaiSa")
        self.assertEqual(config.normalize_champion_name("KaiSa"), "KaiSa")
        self.assertEqual(config.normalize_champion_name("Bel'Veth"), "BelVeth")
        self.assertEqual(config.normalize_champion_name("Twisted Fate"), "TwistedFate")
        self.assertEqual(config.normalize_champion_name("nami"), "Nami")
        self.assertEqual(config.normalize_champion_name("miss fortune"), "MissFortune")

    def test_get_champion_cost(self) -> None:
        """Test champion cost lookup."""
        # Known Set 17 champions
        self.assertEqual(config.get_champion_cost("Aatrox"), 1)
        self.assertEqual(config.get_champion_cost("KaiSa"), 3)
        self.assertEqual(config.get_champion_cost("Bard"), 5)  # Set 17 5-cost
        self.assertEqual(config.get_champion_cost("AurelionSol"), 4)

    def test_should_buy(self) -> None:
        """Test should_buy function."""
        comp = {
            "name": "Test",
            "champions": ["Aatrox", "Briar", "KaiSa"],
            "board_positions": {},
        }
        self.assertTrue(config.should_buy("Aatrox", comp))
        self.assertTrue(config.should_buy("KaiSa", comp))
        self.assertFalse(config.should_buy("Zed", comp))


if __name__ == "__main__":
    unittest.main()
