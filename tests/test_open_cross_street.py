import unittest

from render_street import (
    CROSS_STREET_FAR,
    CROSS_STREET_NEAR,
    SECOND_BLOCK_END,
    RoofShadows,
    build,
)


def bounds_record(box):
    low, high, material = box
    return tuple(low), tuple(high), material


class OpenCrossStreetTest(unittest.TestCase):
    def test_crossing_and_continuation_leave_open_roadway(self):
        for narrow in (False, True):
            for recessed in (False, True):
                options = {
                    "sidewalk_slabs": True,
                    "front_gardens": True,
                    "recessed_windows": recessed,
                    "varied_rooflines": True,
                }
                _, plain = build(457, narrow, **options)
                half, opened = build(457, narrow, open_cross_street=True, **options)
                for side in (-1, 1):
                    self.assertEqual(
                        [bounds_record(box) for box in plain.frontages[side]],
                        [bounds_record(box) for box in opened.frontages[side]],
                    )

                ground_low, ground_high, _ = opened.boxes[0]
                self.assertLess(ground_low[1], CROSS_STREET_NEAR)
                self.assertGreater(ground_high[1], SECOND_BLOCK_END)
                self.assertEqual(ground_high[2], 0)
                far_masonry = []
                for low, high, material in opened.boxes:
                    if high[2] <= 0 or high[1] <= CROSS_STREET_NEAR + 1e-9:
                        continue
                    self.assertGreaterEqual(low[1], CROSS_STREET_FAR - 1e-9)
                    self.assertTrue(high[0] <= -half + 1e-9 or low[0] >= half - 1e-9)
                    if material.brick:
                        far_masonry.append((tuple(low), tuple(high)))
                self.assertGreater(len(far_masonry), 16)
                self.assertGreater(max(high[1] for _, high in far_masonry), 191)
                shadow_masses = {
                    (tuple(low), tuple(high))
                    for low, high in RoofShadows(opened).masses
                }
                self.assertTrue(set(far_masonry) <= shadow_masses)
