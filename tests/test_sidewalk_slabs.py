import unittest

import numpy as np

from render_street import SIDEWALK_SLABS, SidewalkSlabs, build


class SidewalkSlabsTest(unittest.TestCase):
    def test_walking_surface_has_no_open_joints(self):
        for narrow in (False, True):
            half, block = build(1, narrow, sidewalk_slabs=True)
            slabs = [
                (low, high)
                for low, high, material in block.boxes
                if material.name == "Sidewalk slabs"
            ]
            self.assertEqual(len(slabs), 2)
            for low, high in slabs:
                self.assertEqual(low[1], 2 * SIDEWALK_SLABS[0] - 1)
                self.assertEqual(high[1], 2 * SIDEWALK_SLABS[-1] + 1)
                self.assertEqual(high[2], 0.14)
            self.assertAlmostEqual(slabs[0][1][0], -half)
            self.assertAlmostEqual(slabs[1][0][0], half)

    def test_joints_and_curb_dirt_use_world_coordinates(self):
        half = 4.3
        surface = SidewalkSlabs(19, half)
        points = np.array(
            [
                (half + 1, -0.99, 0.14),
                (half + 1, -0.5, 0.14),
                (half + 1, 0.5, 0.14),
                (half + 0.15, 0.5, 0.14),
                (half + 1, 2.5, 0.14),
            ]
        )
        concrete = np.full(points.shape, 150, dtype=np.uint8)
        first = surface.color(concrete, points)
        np.testing.assert_array_equal(
            first, SidewalkSlabs(19, half).color(concrete, points)
        )
        self.assertLess(first[0, 0], first[1, 0])
        self.assertEqual(first[1, 0], first[2, 0])
        self.assertLess(first[3, 0], first[2, 0])
        self.assertNotEqual(first[2, 0], first[4, 0])
