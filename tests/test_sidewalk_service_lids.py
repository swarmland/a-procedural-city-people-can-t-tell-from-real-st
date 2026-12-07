import unittest

import numpy as np

from render_street import SidewalkServiceLids, StreetTrees, StreetUtilities, build


class SidewalkServiceLidsTest(unittest.TestCase):
    def test_sites_fit_on_original_slabs_and_clear_stoops_poles_and_tree_pits(self):
        for seed in (1399, 1409, 1439):
            for narrow, continuous in ((False, True), (True, False)):
                with self.subTest(seed=seed, narrow=narrow, continuous=continuous):
                    half, block = build(
                        seed,
                        narrow,
                        varied_stoops=True,
                        sidewalk_slabs=continuous,
                        front_gardens=True,
                        curb_ramps=True,
                    )
                    utilities = StreetUtilities(seed, half, block, lamps=True)
                    StreetTrees(seed, half, block, utilities, leaf_on=True)
                    lids = SidewalkServiceLids(seed, half, block)
                    self.assertEqual(
                        lids.sites, SidewalkServiceLids(seed, half, block).sites
                    )
                    self.assertEqual(len(lids.sites), 10)
                    for x, y in lids.sites:
                        center = np.array((x, y))
                        lo = center - lids.radius
                        hi = center + lids.radius
                        self.assertTrue(
                            any(
                                mat.name == "Sidewalk slabs"
                                and upper[2] == 0.14
                                and np.all(lower[:2] <= lo)
                                and np.all(upper[:2] >= hi)
                                for lower, upper, mat in block.boxes
                            )
                        )
                        for lower, upper, mat in block.boxes:
                            obstacle = mat.name in {"Utility timber", "Tree pit soil"}
                            stair = (
                                mat.name == "Limestone" and upper[0] - lower[0] > 0.25
                            )
                            if obstacle or stair:
                                nearest = np.clip(center, lower[:2], upper[:2])
                                self.assertGreater(
                                    np.linalg.norm(center - nearest), lids.radius
                                )

    def test_casting_fades_with_footprint_and_adjacent_concrete_is_exact(self):
        half, block = build(1399, False)
        lids = SidewalkServiceLids(1399, half, block)
        cx, cy = lids.sites[0]
        points = np.array(((cx, cy, 0.14), (cx + 0.39, cy, 0.14), (cx, cy, 0.14)))
        stone = np.array(((170, 165, 153), (170, 165, 153), (101, 96, 85)), np.uint8)
        close = lids.color(stone, points, np.full((3, 3), 0.01))
        mid = lids.color(stone, points, np.full((3, 3), 0.16))
        broad = lids.color(stone, points, np.full((3, 3), 0.32))
        self.assertTrue((close[0] < mid[0]).all())
        self.assertTrue((mid[0] < stone[0]).all())
        self.assertTrue((close[2] < close[0]).all())
        np.testing.assert_array_equal(close[1], stone[1])
        np.testing.assert_array_equal(broad, stone)
