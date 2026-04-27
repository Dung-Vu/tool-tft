import unittest

from vision import regions


class VisionRegionsTests(unittest.TestCase):
    def test_regions_exports_only_core_regions(self) -> None:
        self.assertIn("get_shop_region", regions.__all__)
        self.assertIn("get_bench_region", regions.__all__)
        self.assertNotIn("get_item_bench_region", regions.__all__)
        self.assertFalse(hasattr(regions, "get_item_bench_region"))


if __name__ == "__main__":
    unittest.main()
