import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

from render_street import RoadRepairs, render


class RoadRepairTest(unittest.TestCase):
    def test_sites_fit_both_road_widths(self):
        for half in (2.8, 4.3):
            small = RoadRepairs(71, half)
            self.assertEqual(small.sites, RoadRepairs(71, half).sites)
            self.assertTrue(any(cover for _, _, _, cover in small.sites))
            for x, _, radius, _ in small.sites:
                self.assertLess(abs(x) + 1.30 * radius, half)

    def test_opt_in_changes_only_lower_image_and_repeats(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            base, repair, repeat = [
                root / f"{label}.png" for label in ("base", "repair", "repeat")
            ]
            render(71, False, base, 31)
            render(71, False, repair, 31, road_repairs=True)
            render(71, False, repeat, 31, road_repairs=True)
            self.assertEqual(repair.read_bytes(), repeat.read_bytes())
            with Image.open(base) as original, Image.open(repair) as altered:
                changed = np.any(np.asarray(original) != np.asarray(altered), axis=2)
            self.assertGreater(changed.sum(), 1500)
            self.assertFalse(changed[:270].any())
