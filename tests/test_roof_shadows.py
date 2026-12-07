import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

from render_street import Block, Material, RoofShadows, daylight_direction, render


class RoofShadowTest(unittest.TestCase):
    def test_taller_roof_casts_farther_across_ground(self):
        brick = Material("Brick test", (0.3, 0.2, 0.1), brick=True)
        points = np.array(((-4, 0, 0), (-7, 0, 0), (7, 0, 0), (-4, 30, 0)))
        for height, expected in (
            (6.2, (True, False, False, False)),
            (9.05, (True, True, False, False)),
        ):
            block = Block()
            block.box(brick, 4, 0, 0, 4, 22, height)
            np.testing.assert_array_equal(RoofShadows(block).mask(points), expected)

    def test_rebuilds_same_shadow_and_leaves_upper_scene_intact(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            default, shadow, repeat = [
                root / f"{name}.png" for name in ("default", "shadow", "repeat")
            ]
            render(93, True, default, 28)
            render(93, True, shadow, 28, roof_shadows=True)
            render(93, True, repeat, 28, roof_shadows=True)
            self.assertEqual(shadow.read_bytes(), repeat.read_bytes())
            with Image.open(default) as left, Image.open(shadow) as right:
                changed = np.any(np.asarray(left) != np.asarray(right), axis=2)
            self.assertGreater(changed.sum(), 8000)
            self.assertFalse(changed[:250].any())

    def test_soft_pavement_shadow_only_changes_the_edge(self):
        block = Block()
        block.box(
            Material("Brick test", (0.3, 0.2, 0.1), brick=True), 4, 0, 0, 4, 22, 6.2
        )
        for altitude, edge in ((40, 2 - 6.2 / np.tan(np.radians(40))), (90, 2)):
            sun = daylight_direction(90, altitude)
            hard = RoofShadows(block, sun=sun)
            soft = RoofShadows(block, sun=sun, soft=True)
            x = edge + np.linspace(-1, 1, 101)
            points = np.column_stack((x, np.zeros(len(x)), np.zeros(len(x))))
            coverage = soft.pavement_shade(points)
            np.testing.assert_array_equal(
                hard.pavement_shade(points), soft.mask(points)
            )
            self.assertEqual(coverage[0], 0)
            self.assertEqual(coverage[-1], 1)
            self.assertTrue(np.all(np.diff(coverage) >= 0))
            self.assertTrue(np.any((coverage > 0) & (coverage < 1)))

    def test_sun_samples_are_unit_vectors_above_the_horizon(self):
        for azimuth, altitude in ((0, 1), (97, 1), (248, 37), (0, 90)):
            sun = daylight_direction(azimuth, altitude)
            samples = RoofShadows.sun_samples(sun)
            np.testing.assert_allclose(samples[0], sun, atol=1e-15)
            np.testing.assert_allclose(np.linalg.norm(samples, axis=1), 1)
            self.assertTrue(np.all(np.isfinite(samples)))
            self.assertTrue(np.all(samples[:, 2] > 0))
