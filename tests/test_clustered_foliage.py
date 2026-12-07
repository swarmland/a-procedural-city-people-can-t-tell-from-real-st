import unittest

import numpy as np

from render_street import StreetTrees, build, daylight_direction


class ClusteredFoliageTest(unittest.TestCase):
    def test_clusters_stay_connected_inside_their_original_crowns(self):
        for narrow in (False, True):
            with self.subTest(narrow=narrow):
                half, base = build(177, narrow, open_cross_street=True)
                half, changed = build(177, narrow, open_cross_street=True)
                old = StreetTrees(
                    177, half, base, None, leaf_on=True, second_block=True
                )
                new = StreetTrees(
                    177, half, changed, None, clustered=True, second_block=True
                )
                for first, second in zip(old.branches, new.branches, strict=True):
                    for a, b in zip(first, second, strict=True):
                        np.testing.assert_array_equal(a, b)
                self.assertEqual(len(new.leaves), 3 * len(old.leaves))
                twig_tips = np.array(
                    [b for _, b, radius in old.branches if radius <= 0.008]
                )
                for i, (origin, parent_radii, _) in enumerate(old.leaves):
                    core, first, second = new.leaves[3 * i : 3 * i + 3]
                    for center, radii, _ in (core, first, second):
                        reach = np.linalg.norm((center - origin) / parent_radii)
                        self.assertLessEqual(
                            reach + radii[0] / parent_radii[0], 1 + 1e-13
                        )
                    core_distances = np.linalg.norm(
                        (twig_tips - core[0]) / core[1], axis=1
                    )
                    self.assertLessEqual(core_distances.min(), 1 + 1e-13)
                    for center, radii, _ in (first, second):
                        distance = np.linalg.norm((center - core[0]) / parent_radii)
                        self.assertLess(
                            distance, (radii[0] + core[1][0]) / parent_radii[0]
                        )

    def test_shared_projection_keeps_shadows_inside_the_old_canopy(self):
        sun = daylight_direction(243, 44)
        for narrow in (False, True):
            with self.subTest(narrow=narrow):
                half, base = build(179, narrow, open_cross_street=True)
                half, changed = build(179, narrow, open_cross_street=True)
                old = StreetTrees(
                    179, half, base, None, sun, leaf_on=True, second_block=True
                )
                new = StreetTrees(
                    179, half, changed, None, sun, clustered=True, second_block=True
                )
                # The ground projection of each physical leaf center is in shade.
                centers = np.array([center for center, _, _ in new.leaves])
                receivers = centers - centers[:, 2, None] * np.asarray(sun) / sun[2]
                self.assertTrue(new.shadow_mask(receivers).all())
                x, y = np.meshgrid(np.arange(-12, 12, 0.13), np.arange(5, 196, 0.17))
                pavement = np.column_stack((x.ravel(), y.ravel(), np.zeros(x.size)))
                old_mask = old.shadow_mask(pavement)
                new_mask = new.shadow_mask(pavement)
                self.assertGreater(np.count_nonzero(old_mask & ~new_mask), 30)
                self.assertFalse((new_mask & ~old_mask).any())
