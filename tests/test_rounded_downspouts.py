import unittest

import numpy as np

from render_street import (
    DOWNSPOUT_RADIUS,
    SUN,
    Camera,
    Material,
    RoofShadows,
    StreetUtilities,
    build,
    draw_downspout,
)


def box_records(boxes):
    return [(tuple(low), tuple(high), mat) for low, high, mat in boxes]


class RoundedDownspoutsTest(unittest.TestCase):
    def test_existing_pipes_and_frontage_are_preserved_as_anchors(self):
        for narrow, recessed in ((False, True), (True, False)):
            with self.subTest(narrow=narrow, recessed=recessed):
                options = {
                    "front_gardens": True,
                    "recessed_windows": recessed,
                    "window_units": True,
                    "varied_stoops": True,
                }
                half, base = build(1249, narrow, **options)
                _, block = build(1249, narrow, rounded_downspouts=True, **options)
                self.assertEqual(
                    box_records(base.boxes), box_records(block.boxes[: len(base.boxes)])
                )
                self.assertGreater(len(block.downspouts), 50)
                self.assertFalse(base.downspouts)
                for side in (-1, 1):
                    self.assertEqual(
                        box_records(base.frontages[side]),
                        box_records(block.frontages[side]),
                    )
                before = StreetUtilities(1249, half, base, lamps=True, drops=True)
                after = StreetUtilities(1249, half, block, lamps=True, drops=True)
                self.assertEqual(before.poles, after.poles)
                np.testing.assert_array_equal(before.drops, after.drops)
                np.testing.assert_array_equal(
                    RoofShadows(base).masses, RoofShadows(block).masses
                )

                straps = [
                    box for box in block.boxes if box[2].name == "Downspout strap"
                ]
                self.assertEqual(len(straps), 2 * len(block.downspouts))
                for i, (index, heights) in enumerate(block.downspouts.items()):
                    low, high, iron = base.boxes[index]
                    self.assertEqual(iron.name, "Iron")
                    self.assertEqual(low[2], 0.14)
                    center_x, center_y = (low[:2] + high[:2]) / 2
                    side = -1 if center_x < 0 else 1
                    wall = center_x + 0.08 * side
                    self.assertTrue(
                        any(
                            mat.name == "Painted wood"
                            and (lo < (center_x, center_y, high[2])).all()
                            and ((center_x, center_y, high[2]) < hi).all()
                            for lo, hi, mat in base.frontages[side]
                        )
                    )
                    for height, (lo, hi, _) in zip(
                        heights, straps[2 * i : 2 * i + 2], strict=True
                    ):
                        self.assertLess(lo[0], wall)
                        self.assertGreater(hi[0], wall)
                        inner_face = center_x + side * DOWNSPOUT_RADIUS
                        self.assertLess(lo[0], inner_face)
                        self.assertGreater(hi[0], inner_face)
                        self.assertLess(lo[1], center_y)
                        self.assertGreater(hi[1], center_y)
                        self.assertAlmostEqual((lo[2] + hi[2]) / 2, height)

    def test_pipe_hits_lie_on_the_round_surface_at_true_depth(self):
        camera = Camera(4.3, -88, pitch=0, horizontal_fov=56)
        low = np.array((-6.6, -0.055, 0.14))
        high = np.array((-6.49, 0.055, 6.44))
        depth = np.full(camera.rays.shape[:2], np.inf)
        frame = np.zeros(camera.rays.shape, np.uint8)
        draw_downspout(
            camera,
            frame,
            depth,
            low,
            high,
            Material("Iron", (0.036, 0.047, 0.046)),
            (0.86, 3.7),
            SUN,
        )
        visible = np.isfinite(depth)
        self.assertGreater(np.count_nonzero(visible), 1000)
        hits = camera.eye + depth[visible, None] * camera.rays[visible]
        self.assertTrue((hits[:, 2] >= low[2]).all())
        self.assertTrue((hits[:, 2] <= high[2]).all())
        radius = np.linalg.norm(hits[:, :2] - (low[:2] + high[:2]) / 2, axis=1)
        np.testing.assert_allclose(radius, DOWNSPOUT_RADIUS, atol=1e-9)
