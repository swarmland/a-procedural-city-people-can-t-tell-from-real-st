import unittest

import numpy as np

from render_street import RoofShadows, StreetUtilities, build


def box_records(boxes):
    return [(tuple(low), tuple(high), mat) for low, high, mat in boxes]


class DoorTransomsTest(unittest.TestCase):
    def test_panels_fit_above_existing_door_glass_and_preserve_frontages(self):
        for narrow, recessed in ((False, True), (True, False)):
            with self.subTest(narrow=narrow, recessed=recessed):
                options = {
                    "varied_stoops": True,
                    "recessed_windows": recessed,
                    "door_details": True,
                    "door_numbers": True,
                    "entry_lanterns": True,
                    "front_gardens": True,
                    "rounded_downspouts": True,
                    "window_units": True,
                }
                half, original = build(1289, narrow, **options)
                _, block = build(1289, narrow, door_transoms=True, **options)
                self.assertEqual(
                    box_records(original.boxes),
                    box_records(block.boxes[: len(original.boxes)]),
                )
                for side in (-1, 1):
                    self.assertEqual(
                        box_records(original.frontages[side]),
                        box_records(block.frontages[side]),
                    )
                first = StreetUtilities(1289, half, original, lamps=True, drops=True)
                second = StreetUtilities(1289, half, block, lamps=True, drops=True)
                np.testing.assert_array_equal(first.drops, second.drops)
                np.testing.assert_array_equal(
                    RoofShadows(original).masses, RoofShadows(block).masses
                )

                panes = [
                    (lo, hi)
                    for lo, hi, mat in block.boxes
                    if mat.name == "Transom glass"
                ]
                self.assertGreater(len(panes), 12)
                for low, high in panes:
                    center = (low + high) / 2
                    side = -1 if center[0] < 0 else 1
                    casing = [
                        (lo, hi)
                        for lo, hi, mat in original.frontages[side]
                        if mat.name == "Painted wood"
                        and lo[2] == 0.64
                        and np.isclose((lo[1] + hi[1]) / 2, center[1])
                    ]
                    self.assertEqual(len(casing), 1)
                    cast_low, cast_high = casing[0]
                    self.assertGreater(low[1], cast_low[1])
                    self.assertLess(high[1], cast_high[1])
                    self.assertLess(high[2], cast_high[2])

                    door_panes = [
                        hi
                        for lo, hi, mat in original.frontages[side]
                        if mat.name == "Window glass"
                        and lo[2] == 1.66
                        and np.isclose((lo[1] + hi[1]) / 2, center[1])
                    ]
                    self.assertEqual(len(door_panes), 1)
                    self.assertGreater(low[2] - door_panes[0][2], 0.10)

                    edge = cast_high[0] if side < 0 else cast_low[0]
                    rails = [
                        (lo, hi)
                        for lo, hi, mat in block.boxes
                        if mat.name == "Transom frame"
                        and lo[0] < edge < hi[0]
                        and np.isclose((lo[1] + hi[1]) / 2, center[1])
                        and hi[1] > high[1]
                    ]
                    self.assertEqual(len(rails), 2)
                    self.assertTrue(all(rail[1][2] <= cast_high[2] for rail in rails))
