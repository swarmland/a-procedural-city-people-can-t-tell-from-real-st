import unittest

import numpy as np

from render_street import SUN, BrickArch, build


def box_records(boxes):
    return [(tuple(low), tuple(high), mat) for low, high, mat in boxes]


class BrickWindowArchesTest(unittest.TestCase):
    def test_arches_use_original_solid_bands_between_lintels_and_cornices(self):
        for narrow in (False, True):
            for recessed in (False, True):
                with self.subTest(narrow=narrow, recessed=recessed):
                    options = {"front_gardens": True, "recessed_windows": recessed}
                    _, original = build(1337, narrow, **options)
                    _, block = build(1337, narrow, brick_window_arches=True, **options)
                    self.assertFalse(original.brick_arches)
                    self.assertGreater(len(block.brick_arches), 12)
                    self.assertEqual(
                        box_records(original.boxes), box_records(block.boxes)
                    )
                    self.assertEqual(
                        box_records(original.shadow_envelopes),
                        box_records(block.shadow_envelopes),
                    )
                    for index, arch in block.brick_arches.items():
                        low, high, material = original.boxes[index]
                        self.assertTrue(material.brick)
                        self.assertLess(low[2], arch.bottom)
                        self.assertGreater(high[2], arch.top)
                        wall = high[0] if arch.normal > 0 else low[0]
                        same_wall = [
                            (lo, hi, mat)
                            for lo, hi, mat in original.frontages[-arch.normal]
                            if lo[0] - 1e-9 <= wall <= hi[0] + 1e-9
                            and lo[1] < arch.center < hi[1]
                        ]
                        lintels = [
                            hi[2]
                            for lo, hi, mat in same_wall
                            if mat.name == "Limestone" and np.isclose(lo[2], 5.46)
                        ]
                        self.assertEqual(len(lintels), 1)
                        self.assertGreater(arch.bottom, lintels[0])
                        cornices = [
                            lo[2]
                            for lo, hi, mat in same_wall
                            if mat.name == "Painted wood"
                            and lo[2] > 5.7
                            and hi[1] - lo[1] > 4
                        ]
                        self.assertGreater(min(cornices) - arch.top, 0.07)

    def test_ring_edges_and_joints_fade_at_a_broad_footprint(self):
        arch = BrickArch(0, 1)
        crest = arch.bottom + arch.rise + arch.thickness / 2
        points = np.array(((0, 0, crest), (0, 0, arch.bottom + arch.rise / 2)))
        original = np.full((2, 3), (129, 55, 36), np.uint8)
        small = (np.full(2, 0.008), np.full(2, 0.008))
        broad = (np.full(2, 0.32), np.full(2, 0.32))
        color = (0.31, 0.092, 0.052)
        close = arch.color(original, points, small, color, SUN, None)
        far = arch.color(original, points, broad, color, SUN, None)
        self.assertFalse(np.array_equal(close[0], original[0]))
        np.testing.assert_array_equal(close[1], original[1])
        near_change = np.abs(close[0].astype(int) - original[0]).sum()
        far_change = np.abs(far[0].astype(int) - original[0]).sum()
        self.assertLess(far_change, near_change)
