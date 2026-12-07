import unittest
from itertools import pairwise

import numpy as np

from render_street import Camera, RoofShadows, StreetUtilities, build


class StreetUtilityTest(unittest.TestCase):
    def test_poles_and_wire_joints_stay_in_world_space(self):
        for seed, narrow in ((103, False), (131, True)):
            with self.subTest(narrow=narrow):
                half, block = build(seed, narrow, varied_stoops=True)
                utilities = StreetUtilities(seed, half, block)
                poles = [box for box in block.boxes if box[2].name == "Utility timber"]
                self.assertEqual(len(poles), 6)
                self.assertEqual(len({np.sign(x) for x, _, _ in utilities.poles}), 1)
                self.assertGreaterEqual(
                    min(y for _, y, _ in utilities.poles if y > 0), 8
                )
                side = int(np.sign(utilities.poles[0][0]))
                for (low, high, _), (x, y, top) in zip(
                    poles, utilities.poles, strict=True
                ):
                    self.assertAlmostEqual((low[0] + high[0]) / 2, x)
                    self.assertEqual(y % 2, 0)
                    self.assertEqual(low[2], 0.14)
                    self.assertAlmostEqual(high[2], top)
                    self.assertGreater(min(abs(low[0]), abs(high[0])), half + 0.13)
                    self.assertGreater(
                        half + 2.35 - max(abs(low[0]), abs(high[0])), 1.0
                    )
                    for stair_lo, stair_hi, mat in block.frontages[side]:
                        if mat.name == "Limestone" and stair_hi[0] - stair_lo[0] > 0.25:
                            self.assertTrue(
                                high[1] <= stair_lo[1] or low[1] >= stair_hi[1]
                            )
                self.assertEqual(
                    len(RoofShadows(block).masses),
                    len(poles) + sum(mat.brick for _, _, mat in block.boxes),
                )
                spans = list(pairwise(utilities.poles))
                self.assertEqual(len(utilities.cables), 2 * len(spans))
                for i, (start, end) in enumerate(spans):
                    for offset, cable in zip(
                        (-0.24, 0.24), utilities.cables[2 * i : 2 * i + 2], strict=True
                    ):
                        np.testing.assert_allclose(
                            cable[0], np.array(start) + (offset, 0, 0)
                        )
                        np.testing.assert_allclose(
                            cable[-1], np.array(end) + (offset, 0, 0)
                        )
                        self.assertLess(
                            cable[len(cable) // 2, 2], (start[2] + end[2]) / 2
                        )
                        self.assertGreater(cable[:, 2].min(), 5.8)

    def test_visible_wires_respect_nearer_geometry(self):
        half, block = build(103, False)
        utilities = StreetUtilities(103, half, block)
        camera = Camera(half, 32)
        shape = (camera.height, camera.width)
        color = np.zeros((*shape, 3), np.uint8)
        nearest = np.full(shape, np.inf)
        utilities.draw(camera, color, nearest)
        wire = np.isfinite(nearest)
        self.assertGreater(np.count_nonzero(wire), 100)

        blocked = wire & (np.arange(camera.width) % 2 == 0)
        self.assertGreater(np.count_nonzero(blocked), 0)
        self.assertGreater(np.count_nonzero(wire & ~blocked), 0)
        depth = np.full(shape, np.inf)
        depth[blocked] = nearest[blocked] / 2
        frame = np.zeros_like(color)
        utilities.draw(camera, frame, depth)
        np.testing.assert_array_equal(frame[blocked], 0)
        np.testing.assert_array_equal(frame[~blocked], color[~blocked])
        np.testing.assert_array_equal(depth[blocked], nearest[blocked] / 2)
