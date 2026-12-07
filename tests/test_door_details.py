import unittest

import numpy as np

from render_street import FacadeReflections, build

DETAILS = {"Door panel", "Door molding", "Door hardware"}


def box_record(box):
    low, high, material = box
    return tuple(low), tuple(high), material


class DoorDetailsTest(unittest.TestCase):
    def test_millwork_keeps_surrounding_geometry_and_fits_each_leaf(self):
        options = {
            "varied_stoops": True,
            "recessed_windows": True,
            "front_gardens": True,
        }
        for narrow in (False, True):
            _, plain = build(43, narrow, **options)
            _, dressed = build(43, narrow, door_details=True, **options)
            original = [
                box_record(box) for box in dressed.boxes if box[2].name not in DETAILS
            ]
            self.assertEqual(original, [box_record(box) for box in plain.boxes])
            leaves = [
                (low, high)
                for low, high, material in plain.boxes
                if material.name.startswith("Door ")
            ]
            for low, high, material in dressed.boxes:
                if material.name not in DETAILS:
                    continue
                side = np.sign(low[0])
                front = min(abs(low[0]), abs(high[0]))
                matches = [
                    (leaf_low, leaf_high)
                    for leaf_low, leaf_high in leaves
                    if np.sign(leaf_low[0]) == side
                    and leaf_low[1] <= low[1] < high[1] <= leaf_high[1]
                    and 0 <= min(abs(leaf_low[0]), abs(leaf_high[0])) - front < 0.06
                ]
                self.assertEqual(len(matches), 1)
                self.assertGreater(low[2], 0.65)
                self.assertLess(high[2], 1.66)

    def test_coarse_glass_reflections_keep_the_original_door_leaf(self):
        half, plain = build(43, False, front_gardens=True)
        _, dressed = build(43, False, front_gardens=True, door_details=True)
        baseline = FacadeReflections(plain, half + 2.35)
        result = FacadeReflections(dressed, half + 2.35)
        for side in (-1, 1):
            base_start, base_color = baseline.elevations[side]
            start, color = result.elevations[side]
            self.assertEqual(start, base_start)
            np.testing.assert_array_equal(color, base_color)

    def test_both_panel_counts_and_latch_finishes_are_reproducible(self):
        def details():
            _, block = build(43, False, door_details=True)
            return [box_record(box) for box in block.boxes if box[2].name in DETAILS]

        records = details()
        self.assertEqual(records, details())
        self.assertEqual(
            {
                round(high[1] - low[1], 2)
                for low, high, mat in records
                if mat.name == "Door panel"
            },
            {0.27, 0.60},
        )
        self.assertEqual(
            len({mat.color for _, _, mat in records if mat.name == "Door hardware"}), 2
        )
