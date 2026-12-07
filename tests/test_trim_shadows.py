import unittest

import numpy as np

from render_street import Block, Material, TrimShadows, shade


class TrimShadowTest(unittest.TestCase):
    def test_sill_shades_only_intersecting_points_on_sunward_wall(self):
        sill = Material("Limestone", (0.55, 0.48, 0.38))
        block = Block()
        for side in (-1, 1):
            first = len(block.boxes)
            block.box(sill, side * 5.86, 0, 1.12, 0.28, 1.2, 0.11)
            block.frontages[side] = block.boxes[first:]
        for sign in (-1, 1):
            with self.subTest(sign=sign):
                points = np.array(
                    [
                        (-6 * sign, 0, 1.0),
                        (-6 * sign, 0.8, 1.0),
                        (-6 * sign, 0, 0.7),
                        (-6 * sign, 0, 1.3),
                    ]
                )
                sun = (0.8 * sign, 0, 0.6)
                np.testing.assert_array_equal(
                    TrimShadows(block, sun).mask(points, sign),
                    [True, False, False, False],
                )
                self.assertFalse(TrimShadows(block, sun).mask(points, -sign).any())
                self.assertFalse(
                    TrimShadows(block, (0, 0.8, 0.6)).mask(points, sign).any()
                )

    def test_frontage_occlusion_preserves_ambient_light(self):
        stone = Material("Limestone", (0.55, 0.48, 0.38))
        points = np.array([(6, 0, 1.0), (6, 0.8, 1.0)])
        sun = (-0.8, 0, 0.6)
        bright = shade(stone, points, 0, -1, 4.3, sun=sun)
        ambient = shade(stone, points, 0, 1, 4.3, sun=sun)
        mixed = shade(stone, points, 0, -1, 4.3, sun=sun, trim_shadowed=[True, False])
        np.testing.assert_array_equal(mixed[0], ambient[0])
        np.testing.assert_array_equal(mixed[1], bright[1])
        self.assertTrue(np.all(bright[1] > ambient[0]))
