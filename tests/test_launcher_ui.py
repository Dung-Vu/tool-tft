import unittest

import config
from launcher_ui import normalize_champion_entries


class LauncherUITests(unittest.TestCase):
    def test_normalize_champion_entries_accepts_commas_and_aliases(self) -> None:
        champions, unknown = normalize_champion_entries(
            "Kai'Sa, Bel'Veth, nami",
            config.CHAMPION_COSTS.keys(),
        )

        self.assertEqual(champions, ["KaiSa", "BelVeth", "Nami"])
        self.assertEqual(unknown, [])

    def test_normalize_champion_entries_accepts_space_separated_names(self) -> None:
        champions, unknown = normalize_champion_entries(
            "miss fortune nami twisted fate",
            config.CHAMPION_COSTS.keys(),
        )

        self.assertEqual(champions, ["MissFortune", "Nami", "TwistedFate"])
        self.assertEqual(unknown, [])

    def test_normalize_champion_entries_reports_unknown_names(self) -> None:
        champions, unknown = normalize_champion_entries(
            "Nami UnknownUnit KaiSa",
            config.CHAMPION_COSTS.keys(),
        )

        self.assertEqual(champions, ["Nami", "KaiSa"])
        self.assertEqual(unknown, ["UnknownUnit"])


if __name__ == "__main__":
    unittest.main()
