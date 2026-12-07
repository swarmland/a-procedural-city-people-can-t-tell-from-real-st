import unittest

import numpy as np

from render_street import RoofShadows, build


def entrance_geometry(block):
    return [
        (tuple(low), tuple(high), mat)
        for low, high, mat in block.boxes
        if mat.name in {"Window glass", "Limestone"}
        or mat.name.startswith("Door ")
        or (mat.name == "Painted wood" and high[1] - low[1] < 1.6)
    ]


class VariedRooflinesTest(unittest.TestCase):
    def test_chimneys_are_seated_and_used_by_both_shadow_paths(self):
        for narrow in (False, True):
            for recessed in (False, True):
                settings = {
                    "recessed_windows": recessed,
                    "varied_stoops": True,
                    "front_gardens": True,
                }
                _, plain = build(373, narrow, **settings)
                _, varied = build(373, narrow, varied_rooflines=True, **settings)
                self.assertEqual(entrance_geometry(plain), entrance_geometry(varied))
                roof_bodies = [
                    (low, high)
                    for low, high, mat in varied.boxes
                    if mat.name.startswith("Brick ") and high[0] - low[0] > 6
                ]
                self.assertGreater(len({high[2] for _, high in roof_bodies}), 20)
                stacks = [
                    (low, high)
                    for low, high, mat in varied.boxes
                    if mat.name == "Chimney masonry"
                ]
                caps = [
                    (low, high)
                    for low, high, mat in varied.boxes
                    if mat.name == "Chimney cap"
                ]
                self.assertGreater(len(stacks), 8)
                self.assertEqual(len(stacks), len(caps))
                shadow_boxes = {
                    (tuple(low), tuple(high))
                    for low, high in RoofShadows(varied).masses
                }
                for (low, high), (cap_low, cap_high) in zip(stacks, caps, strict=True):
                    seats = [
                        roof_high
                        for roof_low, roof_high in roof_bodies
                        if np.all(roof_low[:2] < low[:2])
                        and np.all(high[:2] < roof_high[:2])
                        and roof_high[2] == low[2]
                    ]
                    self.assertEqual(len(seats), 1)
                    self.assertEqual(cap_low[2], high[2])
                    self.assertIn((tuple(low), tuple(high)), shadow_boxes)
                    self.assertIn((tuple(cap_low), tuple(cap_high)), shadow_boxes)
