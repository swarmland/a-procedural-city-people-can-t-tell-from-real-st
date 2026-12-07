import unittest

import numpy as np

from render_street import (
    CROSS_STREET_FAR,
    CROSS_STREET_NEAR,
    GutterLeaves,
    StreetTrees,
    build,
)


class GutterLeavesTest(unittest.TestCase):
    def test_scatter_is_seeded_on_the_asphalt_beside_pits(self):
        for narrow in (False, True):
            with self.subTest(narrow=narrow):
                half, block = build(769, narrow, curb_ramps=True)
                StreetTrees(769, half, block, None, second_block=True)
                leaves = GutterLeaves(769, half, block)
                self.assertEqual(
                    leaves.clusters, GutterLeaves(769, half, block).clusters
                )
                self.assertEqual(
                    len(leaves.clusters),
                    sum(mat.name == "Tree pit soil" for _, _, mat in block.boxes),
                )
                self.assertGreater(len(leaves.clusters), 3)
                for side, center_y, cluster in leaves.clusters:
                    self.assertGreaterEqual(len(cluster), 22)
                    for x, y, _, _, length, width, _ in cluster:
                        bound = max(length, width * 1.2)
                        self.assertGreater(side * x - bound, half - 0.58)
                        self.assertLess(side * x + bound, half)
                        self.assertLess(abs(y - center_y) + bound, 1.55)
                        self.assertTrue(
                            y + bound < CROSS_STREET_NEAR
                            or y - bound > CROSS_STREET_FAR
                        )

    def test_pixel_footprint_reduces_leaf_coverage_at_distance(self):
        fine = GutterLeaves.coverage(0, 0, 0.004, 0.004, 0.8, 0.6, 0.055, 0.025)
        coarse = GutterLeaves.coverage(0, 0, 0.3, 0.35, 0.8, 0.6, 0.055, 0.025)
        outside = GutterLeaves.coverage(3, 3, 0.3, 0.35, 0.8, 0.6, 0.055, 0.025)
        self.assertGreater(fine, 0.8)
        self.assertGreater(coarse, 0.0)
        self.assertLess(coarse, 0.1)
        self.assertEqual(outside, 0.0)

        half, block = build(769, False)
        StreetTrees(769, half, block, None)
        leaves = GutterLeaves(769, half, block)
        side, y, cluster = leaves.clusters[0]
        x, leaf_y = cluster[0][:2]
        points = np.array([(x, leaf_y, 0), (0, y, 0), (side * (half + 0.02), y, 0)])
        color = np.full((len(points), 3), 90, dtype=np.uint8)
        painted = leaves.color(color, points, np.full((len(points), 2), 0.006))
        self.assertFalse((painted[0] == color[0]).all())
        np.testing.assert_array_equal(painted[1:], color[1:])
