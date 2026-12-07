import unittest

import numpy as np

from render_street import DampAsphalt


class DampAsphaltTest(unittest.TestCase):
    def test_patch_shapes_are_seeded_local_and_have_soft_edges(self):
        for half in (2.8, 4.3):
            with self.subTest(half=half):
                pavement = DampAsphalt(631, half)
                self.assertEqual(pavement.patches, DampAsphalt(631, half).patches)
                self.assertNotEqual(pavement.patches, DampAsphalt(641, half).patches)
                step = np.linspace(-1.6, 1.6, 161)
                for x, y, rx, ry, _ in pavement.patches:
                    self.assertLess(abs(x) + 1.5 * rx, half)
                    points = np.column_stack(
                        (x + rx * step, y + ry * step * 0.1, np.zeros(len(step)))
                    )
                    fine = pavement.coverage(points, np.full((len(step), 2), 0.025))
                    coarse = pavement.coverage(points, np.full((len(step), 2), 0.24))
                    self.assertEqual(fine[len(step) // 2], 1)
                    self.assertEqual(fine[0], 0)
                    self.assertEqual(fine[-1], 0)
                    self.assertGreater(
                        ((coarse > 0) & (coarse < 1)).sum(),
                        ((fine > 0) & (fine < 1)).sum(),
                    )

    def test_shimmer_is_directional_and_dry_pixels_keep_their_color(self):
        pavement = DampAsphalt(631, 4.3)
        x, y, _, _, _ = pavement.patches[0]
        points = np.array([(x, y, 0)] * 3 + [(x, -30, 0)])
        vertical = np.array((0.07, 0.40, 0.82, 0.07))
        rays = np.column_stack((np.sqrt(1 - vertical**2), np.zeros(4), -vertical))
        source = np.full((4, 3), 83, dtype=np.uint8)
        footprint = np.full((4, 2), 0.06)
        color = pavement.color(source, points, rays, footprint)
        self.assertTrue((color[0] > color[1]).all())
        self.assertTrue((color[1] > color[2]).all())
        self.assertTrue((color[2] < source[2]).all())
        np.testing.assert_array_equal(color[3], source[3])
        np.testing.assert_array_equal(
            color, pavement.color(source, points, rays * 3.5, footprint)
        )
