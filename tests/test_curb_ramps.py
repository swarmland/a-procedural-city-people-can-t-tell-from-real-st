import unittest

import numpy as np

from render_street import (
    CROSS_STREET_FAR,
    CROSS_STREET_NEAR,
    Camera,
    StreetSigns,
    build,
)


class CurbRampsTest(unittest.TestCase):
    def test_ramps_replace_only_the_sidewalk_ends(self):
        for narrow in (False, True):
            with self.subTest(narrow=narrow):
                half, block = build(541, narrow, curb_ramps=True)
                StreetSigns(541, half, block)
                concrete = [
                    (low, high)
                    for low, high, mat in block.boxes
                    if mat.name == "Sidewalk slabs"
                ]
                asphalt = next(
                    (low, high)
                    for low, high, mat in block.boxes
                    if mat.name == "Weathered asphalt"
                )
                posts = [
                    (low, high)
                    for low, high, mat in block.boxes
                    if mat.name == "Street sign post" and low[2] == 0.14
                ]
                self.assertEqual(len(block.curb_ramps), 4)
                self.assertEqual(len(posts), 2)
                for low, high in posts:
                    self.assertTrue(
                        any(
                            np.all(walk_low[:2] <= low[:2])
                            and np.all(high[:2] <= walk_high[:2])
                            and low[2] == walk_high[2]
                            for walk_low, walk_high in concrete
                        )
                    )
                for ramp in block.curb_ramps:
                    left, right = sorted((abs(ramp.left), abs(ramp.right)))
                    self.assertGreater(left, half)
                    self.assertLess(right, half + 2.35)
                    self.assertIn(ramp.road_y, (CROSS_STREET_NEAR, CROSS_STREET_FAR))
                    self.assertEqual(asphalt[1][2], 0.0)
                    self.assertLess(asphalt[0][1], ramp.road_y)
                    self.assertGreater(asphalt[1][1], ramp.road_y)
                    self.assertAlmostEqual(
                        ramp.slope * (ramp.sidewalk_y - ramp.road_y), 0.14
                    )
                    near, far = sorted((ramp.road_y, ramp.sidewalk_y))
                    for low, high in concrete:
                        overlap_x = min(high[0], ramp.right) - max(low[0], ramp.left)
                        overlap_y = min(high[1], far) - max(low[1], near)
                        self.assertLessEqual(min(overlap_x, overlap_y), 1e-10)
                    self.assertTrue(
                        any(
                            low[0] <= ramp.left
                            and high[0] >= ramp.right
                            and min(
                                abs(low[1] - ramp.sidewalk_y),
                                abs(high[1] - ramp.sidewalk_y),
                            )
                            < 1e-10
                            and high[2] == 0.14
                            for low, high in concrete
                        )
                    )

    def test_ramps_respect_existing_depth(self):
        half, block = build(541, False, curb_ramps=True)
        camera = Camera(half, 20, along=116, pitch=-6, horizontal_fov=75)
        shape = camera.rays.shape[:2]
        for ramp in block.curb_ramps:
            frame = np.zeros((*shape, 3), dtype=np.uint8)
            depth = np.full(shape, np.inf)
            ramp.draw(camera, frame, depth, half, {}, None, None)
            hit = np.isfinite(depth)
            self.assertGreater(hit.sum(), 100)
            points = camera.eye + depth[hit, None] * camera.rays[hit]
            self.assertTrue(np.all((points[:, 2] > 0) & (points[:, 2] < 0.14)))
            np.testing.assert_allclose(
                points[:, 2], ramp.slope * (points[:, 1] - ramp.road_y), atol=1e-13
            )
            depth[hit] /= 2
            frame[:] = 0
            ramp.draw(camera, frame, depth, half, {}, None, None)
            self.assertFalse(frame.any())
