import unittest

import numpy as np

from render_street import (
    CROSS_STREET_FAR,
    CROSS_STREET_NEAR,
    FAR_ROAD_END,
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

    def test_second_block_openings_attach_to_both_frontage_orientations(self):
        for narrow in (False, True):
            half, block = build(458, narrow, open_cross_street=True)
            fascia = half + 2.35
            front = CROSS_STREET_FAR + 2.35
            walls = [
                (low, high)
                for low, high, mat in block.boxes
                if mat.brick and low[1] >= front - 1e-8
            ]
            walk = [
                (low, high)
                for low, high, mat in block.boxes
                if mat.name == "Sidewalk slabs" and low[1] >= CROSS_STREET_FAR
            ]
            orientations = set()
            thresholds = 0
            for low, high, mat in block.boxes:
                if mat.name not in {
                    "Distant glazing",
                    "Distant window frame",
                    "Distant door",
                    "Distant threshold",
                }:
                    continue
                attached = []
                for wall_low, wall_high in walls:
                    if low[2] < wall_low[2] or high[2] > wall_high[2]:
                        continue
                    for axis in (0, 1):
                        along = 1 - axis
                        face = front if axis == 1 else fascia
                        if not (
                            wall_low[along] <= low[along]
                            and high[along] <= wall_high[along]
                        ):
                            continue
                        for wall_face in (wall_low[axis], wall_high[axis]):
                            if np.isclose(abs(wall_face), face) and (
                                low[axis] - 0.12 <= wall_face <= high[axis] + 0.12
                            ):
                                attached.append(axis)
                self.assertEqual(len(attached), 1, (mat.name, low, high))
                orientations.update(attached)
                if mat.name == "Distant threshold":
                    thresholds += 1
                    self.assertTrue(
                        any(
                            np.all(walk_low[:2] - 1e-9 <= low[:2])
                            and np.all(high[:2] <= walk_high[:2] + 1e-9)
                            and low[2] == walk_high[2]
                            for walk_low, walk_high in walk
                        )
                    )
            self.assertEqual(orientations, {0, 1})
            self.assertGreater(thresholds, 15)

    def test_background_layers_leave_a_supported_continuation(self):
        for narrow in (False, True):
            for recessed in (False, True):
                options = {"open_cross_street": True, "recessed_windows": recessed}
                half, block = build(481, narrow, **options)
                _, repeat = build(481, narrow, **options)
                background = [
                    (low, high, mat)
                    for low, high, mat in block.boxes
                    if mat.name == "Background masonry"
                ]
                self.assertEqual(
                    [bounds_record(box) for box in background],
                    [
                        bounds_record(box)
                        for box in repeat.boxes
                        if box[2].name == "Background masonry"
                    ],
                )
                ground_low, ground_high, _ = block.boxes[0]
                self.assertEqual(ground_high[1], FAR_ROAD_END)
                self.assertEqual(ground_high[2], 0)
                self.assertGreater(len(background), 20)
                self.assertTrue(any(low[1] < 225 for low, _, _ in background))
                self.assertTrue(any(low[1] > 290 for low, _, _ in background))
                shadow_masses = {
                    (tuple(low), tuple(high)) for low, high in RoofShadows(block).masses
                }
                for low, high, _ in background:
                    self.assertGreater(low[1], SECOND_BLOCK_END)
                    self.assertEqual(low[2], ground_high[2])
                    self.assertTrue(low[0] > half or high[0] < -half)
                    self.assertTrue(np.all(low[:2] >= ground_low[:2]))
                    self.assertTrue(np.all(high[:2] <= ground_high[:2]))
                    self.assertIn((tuple(low), tuple(high)), shadow_masses)
