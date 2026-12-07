import unittest

import numpy as np

from render_street import Material, RoofShadows, StreetUtilities, build


class UtilityDropsTest(unittest.TestCase):
    def test_drops_attach_to_original_geometry_without_moving_it(self):
        for seed, narrow, recessed, gardens in (
            (1061, False, True, True),
            (1093, True, True, True),
            (1123, True, False, False),
        ):
            with self.subTest(seed=seed, narrow=narrow):
                options = {
                    "varied_stoops": True,
                    "recessed_windows": recessed,
                    "front_gardens": gardens,
                }
                half, base = build(seed, narrow, **options)
                _, block = build(seed, narrow, **options)
                original = StreetUtilities(seed, half, base, lamps=True)
                utility = StreetUtilities(seed, half, block, lamps=True, drops=True)
                self.assertEqual(original.poles, utility.poles)
                np.testing.assert_array_equal(original.cables, utility.cables)
                np.testing.assert_array_equal(original.lamp_arms, utility.lamp_arms)
                np.testing.assert_array_equal(
                    RoofShadows(base).masses, RoofShadows(block).masses
                )
                self.assertEqual(
                    [(tuple(lo), tuple(hi), mat) for lo, hi, mat in base.boxes],
                    [(tuple(lo), tuple(hi), mat) for lo, hi, mat in block.boxes],
                )
                self.assertTrue(utility.drops)
                self.assertLessEqual(len(utility.drops), len(utility.poles) // 2)
                self.assertFalse(original.drops)

                for line in utility.drops:
                    start, end = line[0], line[-1]
                    destinations = []
                    for point, material_test in (
                        (start, lambda mat: mat.name == "Utility timber"),
                        (end, lambda mat: mat.brick),
                    ):
                        hosts = [
                            (low, high)
                            for low, high, mat in block.boxes
                            if material_test(mat)
                            and np.all(low < point)
                            and np.all(point < high)
                        ]
                        self.assertEqual(len(hosts), 1)
                        destinations.extend(hosts)
                    pole, brick = destinations
                    pole_face = pole[1][0] if utility.side > 0 else pole[0][0]
                    brick_face = brick[0][0] if utility.side > 0 else brick[1][0]
                    self.assertAlmostEqual(abs(start[0] - pole_face), 0.014)
                    self.assertAlmostEqual(abs(end[0] - brick_face), 0.016)
                    self.assertTrue((np.diff(line[:, 0]) * utility.side > 0).all())
                    self.assertAlmostEqual(line[:, 2].min(), 3.22)

    def test_clearance_uses_stationary_axes_and_cable_radius(self):
        half, block = build(1061, False)
        utility = StreetUtilities(1061, half, block)
        line = np.array(((0, 0, 3.4), (1, 0, 3.4), (2, 0, 3.4)))
        brick = Material("Brick", (0.3, 0.2, 0.1), brick=True)
        high = np.array((1.8, 0.2, 3.5))
        outside = np.array((0.2, 0.015, 3.3))
        inside = np.array((0.2, 0.005, 3.3))
        self.assertTrue(
            utility.drop_is_clear(line, [(outside, high, brick)], None, None)
        )
        self.assertFalse(
            utility.drop_is_clear(line, [(inside, high, brick)], None, None)
        )
