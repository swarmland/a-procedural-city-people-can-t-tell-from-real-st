import unittest

import numpy as np

from render_street import CROSS_STREET_FAR, SUN, Camera, build


class MarketAwningTest(unittest.TestCase):
    def test_attached_awning_preserves_existing_shop_and_headroom(self):
        for seed, narrow in ((812, False), (813, True)):
            with self.subTest(seed=seed, narrow=narrow):
                _, base = build(seed, narrow, corner_storefront=True, curb_ramps=True)
                _, new = build(seed, narrow, market_awning=True, curb_ramps=True)
                original = [
                    (tuple(low), tuple(high), mat) for low, high, mat in base.boxes
                ]
                carried = [
                    (tuple(low), tuple(high), mat)
                    for low, high, mat in new.boxes
                    if not mat.name.startswith("Market awning ")
                ]
                self.assertEqual(carried, original)
                self.assertEqual(base.curb_ramps, new.curb_ramps)
                np.testing.assert_array_equal(
                    base.storefront_label, new.storefront_label
                )
                awning = new.market_awning
                self.assertGreater(awning.rear_height, awning.front_height)
                self.assertGreater(
                    awning.wall_y - awning.reach - CROSS_STREET_FAR, 1.75
                )
                self.assertGreater(awning.valance_bottom - 0.14, 2.34)
                fascia_top = next(
                    high[2]
                    for _, high, mat in base.boxes
                    if mat.name == "Storefront fascia"
                )
                self.assertGreater(awning.valance_bottom, fascia_top)
                rear_rail = next(
                    (low, high)
                    for low, high, mat in new.boxes
                    if mat.name == "Market awning frame"
                )
                self.assertGreater(rear_rail[1][1], awning.wall_y)
                self.assertLess(rear_rail[0][2], awning.rear_height)
                self.assertGreater(rear_rail[1][2], awning.rear_height)

    def test_depth_from_above_and_below_and_local_direct_shadow(self):
        half, block = build(812, False, market_awning=True)
        awning = block.market_awning
        sun = np.array((0, -0.75, 0.66))
        points = np.array(
            (
                (awning.x, awning.wall_y - 0.1, 2.30),
                (awning.x + 3, awning.wall_y - 0.1, 2.30),
                (awning.x, awning.wall_y - 0.1, 2.90),
            )
        )
        np.testing.assert_array_equal(awning.shadow(points, sun), (True, False, False))
        for z, pitch in ((2.2, 15), (3.2, -15)):
            with self.subTest(height=z):
                camera = Camera(half, 0, pitch=pitch, horizontal_fov=95)
                camera.eye = np.array((awning.x, awning.wall_y - 0.85, z))
                shape = camera.rays.shape[:2]
                frame = np.zeros((*shape, 3), dtype=np.uint8)
                depth = np.full(shape, np.inf)
                awning.draw(camera, frame, depth, SUN)
                visible = np.isfinite(depth)
                self.assertGreater(visible.sum(), 100)
                hits = camera.eye + depth[visible, None] * camera.rays[visible]
                np.testing.assert_allclose(
                    hits[:, 2],
                    awning.rear_height + (hits[:, 1] - awning.wall_y) * awning.slope,
                    atol=1e-12,
                )
                frame[:] = 0
                depth[visible] /= 2
                awning.draw(camera, frame, depth, SUN)
                self.assertFalse(frame.any())
