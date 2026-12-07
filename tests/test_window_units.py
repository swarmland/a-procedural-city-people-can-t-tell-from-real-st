import unittest

import numpy as np

from render_street import RoofShadows, StreetUtilities, build


def box_records(boxes):
    return [(tuple(low), tuple(high), mat) for low, high, mat in boxes]


class WindowUnitsTest(unittest.TestCase):
    def test_units_seat_in_upper_sills_and_preserve_the_existing_frontage(self):
        for narrow in (False, True):
            for recessed in (False, True):
                with self.subTest(narrow=narrow, recessed=recessed):
                    options = {
                        "recessed_windows": recessed,
                        "window_boxes": True,
                        "basement_windows": True,
                        "front_gardens": True,
                        "open_cross_street": True,
                    }
                    half, before = build(1201, narrow, **options)
                    _, after = build(1201, narrow, window_units=True, **options)
                    self.assertEqual(
                        box_records(before.boxes),
                        box_records(after.boxes[: len(before.boxes)]),
                    )
                    self.assertEqual(
                        box_records(before.shadow_envelopes),
                        box_records(after.shadow_envelopes),
                    )
                    for side in (-1, 1):
                        self.assertEqual(
                            box_records(before.frontages[side]),
                            box_records(after.frontages[side]),
                        )
                    old_lines = StreetUtilities(
                        1201, half, before, lamps=True, drops=True
                    )
                    new_lines = StreetUtilities(
                        1201, half, after, lamps=True, drops=True
                    )
                    np.testing.assert_array_equal(old_lines.drops, new_lines.drops)
                    np.testing.assert_array_equal(
                        RoofShadows(before).masses, RoofShadows(after).masses
                    )

                    units = [
                        (lo, hi)
                        for lo, hi, mat in after.boxes
                        if mat.name == "Window AC housing"
                    ]
                    self.assertGreater(len(units), 8)
                    for low, high in units:
                        center = (low + high) / 2
                        side = -1 if center[0] < 0 else 1
                        self.assertAlmostEqual(low[2], 3.86)
                        self.assertAlmostEqual(high[2] - low[2], 0.315)
                        host = [
                            (lo, hi)
                            for lo, hi, mat in before.frontages[side]
                            if mat.name == "Limestone"
                            and np.isclose(hi[2], low[2])
                            and np.isclose((lo[1] + hi[1]) / 2, center[1])
                        ]
                        self.assertEqual(len(host), 1)
                        sill_low, sill_high = host[0]
                        self.assertLess(sill_low[0], center[0])
                        self.assertLess(center[0], sill_high[0])
                        self.assertGreater(low[1], sill_low[1])
                        self.assertLess(high[1], sill_high[1])

                        rails = [
                            (lo, hi)
                            for lo, hi, mat in before.frontages[side]
                            if mat.name == "Painted wood"
                            and np.isclose(lo[2], low[2])
                            and np.isclose((lo[1] + hi[1]) / 2, center[1])
                            and lo[1] < low[1] < high[1] < hi[1]
                        ]
                        self.assertEqual(len(rails), 1)
                        rail_low, rail_high = rails[0]
                        self.assertGreater(
                            min(high[0], rail_high[0]), max(low[0], rail_low[0])
                        )
