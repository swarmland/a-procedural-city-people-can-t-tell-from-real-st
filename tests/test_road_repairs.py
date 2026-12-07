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

    def test_negative_world_site_has_varied_contour_and_feathered_cover(self):
        repairs = RoadRepairs(71, 2.8)
        cx, cy, radius = -1.1, -5.0, 0.72
        directions = np.linspace(0, 2 * np.pi, 48, endpoint=False)
        distances = np.linspace(0, 1.24 * radius, 400)
        across = np.sin(directions[:, None]) * distances
        along = np.cos(directions[:, None]) * distances
        x = cx + along - 0.122 * across
        y = cy + 1.22 * across
        points = np.stack((x, y, np.zeros_like(x)), axis=-1).reshape(-1, 3)
        shaded = np.full(points.shape, 180, dtype=np.uint8)

        repairs.sites = [(cx, cy, radius, False)]
        patches = repairs.color(shaded, points)[:, 0].reshape(x.shape).astype(int)
        last_dark = (patches < 179).sum(axis=1)
        self.assertGreater(np.ptp(last_dark), 30)
        self.assertGreater(np.ptp(patches[:, :80]), 4)
        self.assertLessEqual(np.abs(np.diff(patches, axis=1)).max(), 3)
        np.testing.assert_array_equal(patches[:, -1], 180)

        repairs.sites = [(cx, cy, radius, True)]
        covers = repairs.color(shaded, points)[:, 0].reshape(x.shape).astype(int)
        self.assertLessEqual(np.abs(np.diff(covers, axis=1)).max(), 7)
        self.assertLess(covers[0, np.searchsorted(distances, 0.34)], covers[0, 0])
        np.testing.assert_array_equal(covers[:, -1], 180)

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
