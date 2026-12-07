import unittest

import numpy as np

from render_street import StreetUtilities, build


class StreetLampsTest(unittest.TestCase):
    def test_lamps_preserve_poles_and_cables_and_seat_above_traffic(self):
        settings = {
            "varied_stoops": True,
            "front_gardens": True,
            "recessed_windows": True,
        }
        for seed in (607, 617):
            for narrow in (False, True):
                with self.subTest(seed=seed, narrow=narrow):
                    half, base = build(seed, narrow, **settings)
                    half, with_lamps = build(seed, narrow, **settings)
                    existing = StreetUtilities(seed, half, base)
                    utilities = StreetUtilities(seed, half, with_lamps, lamps=True)
                    self.assertEqual(utilities.poles, existing.poles)
                    np.testing.assert_array_equal(utilities.cables, existing.cables)
                    self.assertEqual(
                        [(tuple(lo), tuple(hi), mat) for lo, hi, mat in base.boxes],
                        [
                            (tuple(lo), tuple(hi), mat)
                            for lo, hi, mat in with_lamps.boxes[: len(base.boxes)]
                        ],
                    )
                    self.assertFalse(existing.lamp_arms)
                    equipped_poles = utilities.poles[1::2]
                    self.assertGreater(len(equipped_poles), 1)
                    self.assertEqual(len(utilities.lamp_arms), len(equipped_poles) * 2)
                    self.assertEqual(
                        len(with_lamps.boxes) - len(base.boxes), len(equipped_poles) * 4
                    )
                    for index, (x, y, z) in enumerate(equipped_poles):
                        first, second = utilities.lamp_arms[index * 2 : index * 2 + 2]
                        start, joint = first
                        tip = second[1]
                        np.testing.assert_array_equal(joint, second[0])
                        self.assertAlmostEqual(
                            start[0], x - utilities.side * utilities.pole_width / 2
                        )
                        self.assertEqual(start[1], y)
                        self.assertLess(start[2], z - 0.50)
                        first_box = len(base.boxes) + index * 4
                        mount, head, rim, lens = with_lamps.boxes[
                            first_box : first_box + 4
                        ]
                        self.assertTrue(
                            np.all(mount[0] <= start) and np.all(start <= mount[1])
                        )
                        self.assertTrue(
                            np.all(head[0] <= tip) and np.all(tip <= head[1])
                        )
                        self.assertAlmostEqual(head[0][2], rim[1][2])
                        self.assertAlmostEqual(rim[0][2], lens[1][2])
                        for low, high, _ in (head, rim, lens):
                            self.assertGreater(low[2], 5.9)
                            self.assertLess(max(abs(low[0]), abs(high[0])), half)
                        nearby_wire_heights = [
                            np.interp([y - 0.22, y + 0.22], wire[:, 1], wire[:, 2])
                            for wire in utilities.cables
                            if wire[0, 1] <= y <= wire[-1, 1]
                        ]
                        self.assertTrue(nearby_wire_heights)
                        self.assertGreater(
                            np.min(nearby_wire_heights) - head[1][2], 0.38
                        )
