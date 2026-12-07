import unittest
from itertools import pairwise

from render_street import build


class StoopGeometryTest(unittest.TestCase):
    def test_varied_stoops_connect_each_outer_door_to_the_pavement(self):
        for narrow in (False, True):
            with self.subTest(narrow=narrow):
                half, block = build(83, narrow, varied_stoops=True)
                _, baseline = build(83, narrow)
                profiles = set()
                bays = set()
                for side, frontage in block.frontages.items():
                    houses = [box for box in frontage if box[2].brick]
                    doors = [box for box in frontage if box[2].name.startswith("Door ")]
                    old_doors = [
                        box
                        for box in baseline.frontages[side]
                        if box[2].name.startswith("Door ")
                    ]
                    stairs = [
                        (low, high)
                        for low, high, mat in frontage
                        if mat.name == "Limestone" and high[0] - low[0] > 0.25
                    ]
                    for house, door, old_door in zip(
                        houses, doors, old_doors, strict=True
                    ):
                        house_low, house_high, _ = house
                        door_low, door_high, door_material = door
                        self.assertEqual(door_material, old_door[2])
                        door_center = (door_low[1] + door_high[1]) / 2
                        position = (door_center - house_low[1]) / (
                            house_high[1] - house_low[1]
                        )
                        self.assertAlmostEqual(min(position, 1 - position), 1 / 6)
                        bays.add(position > 0.5)

                        steps = sorted(
                            (
                                (lo, hi)
                                for lo, hi in stairs
                                if lo[1] < door_center < hi[1]
                            ),
                            key=lambda step: step[0][2],
                        )
                        profiles.add(len(steps))
                        self.assertIn(len(steps), (3, 4))
                        self.assertAlmostEqual(steps[0][0][2], 0.14)
                        self.assertAlmostEqual(steps[-1][1][2], door_low[2])
                        for lo, hi in steps:
                            self.assertAlmostEqual((lo[1] + hi[1]) / 2, door_center)
                            self.assertGreaterEqual(lo[1], house_low[1])
                            self.assertLessEqual(hi[1], house_high[1])
                            self.assertGreaterEqual(
                                min(abs(lo[0]), abs(hi[0])) - half - 0.13, 1.0
                            )
                            self.assertAlmostEqual(
                                max(abs(lo[0]), abs(hi[0])), half + 2.35
                            )
                        for (lo, hi), (next_lo, next_hi) in pairwise(steps):
                            self.assertAlmostEqual(hi[2], next_lo[2])
                            self.assertLess(next_hi[0] - next_lo[0], hi[0] - lo[0])
                        self.assertLess(steps[-1][0][1], door_low[1])
                        self.assertGreater(steps[-1][1][1], door_high[1])
                self.assertEqual(profiles, {3, 4})
                self.assertEqual(bays, {False, True})
