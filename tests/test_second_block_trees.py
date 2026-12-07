import unittest

import numpy as np

from render_street import (
    CROSS_STREET_FAR,
    SECOND_BLOCK_END,
    StreetTrees,
    StreetUtilities,
    build,
    daylight_direction,
)


class SecondBlockTreesTest(unittest.TestCase):
    def test_additional_trees_preserve_every_near_branch_and_leaf(self):
        for narrow in (False, True):
            with self.subTest(narrow=narrow):
                half, base = build(593, narrow, curb_ramps=True)
                half, new = build(593, narrow, curb_ramps=True)
                base_trees = StreetTrees(
                    593, half, base, StreetUtilities(593, half, base), leaf_on=True
                )
                new_trees = StreetTrees(
                    593,
                    half,
                    new,
                    StreetUtilities(593, half, new),
                    leaf_on=True,
                    second_block=True,
                )
                self.assertGreater(len(new_trees.branches), len(base_trees.branches))
                self.assertGreater(len(new_trees.leaves), len(base_trees.leaves))
                for attr in ("branches", "leaves", "projected", "projected_leaves"):
                    old = getattr(base_trees, attr)
                    extra = getattr(new_trees, attr)
                    for first, second in zip(old, extra[: len(old)], strict=True):
                        for a, b in zip(first, second, strict=True):
                            np.testing.assert_array_equal(a, b)

    def test_far_trees_attach_to_sidewalk_and_cast_shade(self):
        sun = daylight_direction(68, 44)
        for narrow in (False, True):
            with self.subTest(narrow=narrow):
                half, block = build(599, narrow, curb_ramps=True)
                trees = StreetTrees(
                    599,
                    half,
                    block,
                    None,
                    sun,
                    leaf_on=True,
                    first_block=False,
                    second_block=True,
                )
                pits = [
                    (low, high)
                    for low, high, mat in block.boxes
                    if mat.name == "Tree pit soil"
                ]
                sidewalks = [
                    (low, high)
                    for low, high, mat in block.boxes
                    if mat.name == "Sidewalk slabs"
                ]
                roots = [start for start, _, r in trees.branches if r == 0.13]
                self.assertEqual(len(pits), 3)
                self.assertEqual(len(roots), 3)
                for root, (low, high) in zip(roots, pits, strict=True):
                    self.assertGreater(low[1], CROSS_STREET_FAR + 10)
                    self.assertLess(high[1], SECOND_BLOCK_END)
                    self.assertAlmostEqual(root[2], high[2])
                    np.testing.assert_allclose(root[:2], (low[:2] + high[:2]) / 2)
                    self.assertTrue(
                        any(
                            np.all(walk_low[:2] <= low[:2])
                            and np.all(high[:2] <= walk_high[:2])
                            and low[2] < walk_high[2] < high[2]
                            for walk_low, walk_high in sidewalks
                        )
                    )
                for a, b, radius in trees.branches:
                    self.assertLess(max(abs(a[0]), abs(b[0])) + radius, half + 2.20)
                for location, radii, _ in trees.leaves:
                    self.assertLess(abs(location[0]) + radii[0], half + 2.20)
                ray = (trees.branches[0][0] + trees.branches[0][1]) / 2
                receiver = ray - ray[2] * np.asarray(sun) / sun[2]
                self.assertTrue(trees.shadow_mask(receiver[None, :])[0])
