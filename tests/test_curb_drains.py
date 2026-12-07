import unittest

import numpy as np

from render_street import CrosswalkPaint, CurbDrains, build


class CurbDrainsTest(unittest.TestCase):
    def test_four_grates_stay_on_asphalt_outside_ramps_and_paint(self):
        for narrow in (False, True):
            with self.subTest(narrow=narrow):
                half, block = build(557, narrow, curb_ramps=True)
                drains = CurbDrains(half)
                self.assertEqual(len(set(drains.centers)), 4)
                for x, y in drains.centers:
                    self.assertGreater(abs(x) - 0.21, half - 0.52)
                    self.assertLess(abs(x) + 0.21, half)
                    self.assertTrue(
                        all(
                            x + 0.21 < ramp.left or x - 0.21 > ramp.right
                            for ramp in block.curb_ramps
                        )
                    )
                    xs, ys = np.meshgrid(
                        x + np.linspace(-0.21, 0.21, 5),
                        y + np.linspace(-0.39, 0.39, 9),
                    )
                    points = np.column_stack(
                        (xs.ravel(), ys.ravel(), np.zeros(xs.size))
                    )
                    flat = np.full((len(points), 3), 127, dtype=np.uint8)
                    painted = CrosswalkPaint(557, half).color(flat, points)
                    np.testing.assert_array_equal(painted, flat)

    def test_filtered_slots_and_rim_match_dense_sampling(self):
        drains = CurbDrains(4.3)
        cx, cy = drains.centers[0]
        for dx, dy, width, length in (
            (0.0, 0.10, 0.14, 0.20),
            (0.14, 0.32, 0.18, 0.25),
            (-0.30, -0.33, 0.60, 0.35),
            (4.0, 0.0, 9.0, 0.9),  # One large footprint overlaps two grates.
        ):
            with self.subTest(dx=dx, dy=dy, width=width, length=length):
                midpoint = np.array([[cx + dx, cy + dy, 0]])
                footprint = np.array([[width, length]])
                base = np.full((1, 3), 255, dtype=np.uint8)
                filtered = drains.color(base, midpoint, footprint)[0, 0]
                samples = (np.arange(768) + 0.5) / 768 - 0.5
                sx = midpoint[0, 0] + samples[:, None] * width
                sy = midpoint[0, 1] + samples[None, :] * length
                expected = 0.0
                for x, y in drains.centers:
                    outer = (abs(sx - x) < 0.21) & (abs(sy - y) < 0.39)
                    inner = (abs(sx - x) < 0.163) & (abs(sy - y) < 0.341)
                    slot = (sy - y) % 0.062 < 0.062 * 0.49
                    expected += (
                        0.33 * (outer & ~inner) + (0.15 + 0.53 * slot) * inner
                    ).mean()
                self.assertAlmostEqual(filtered, 255 * (1 - expected), delta=1)
