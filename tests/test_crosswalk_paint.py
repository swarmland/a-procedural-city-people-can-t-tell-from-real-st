import unittest

import numpy as np

from render_street import CROSS_STREET_FAR, CROSS_STREET_NEAR, CrosswalkPaint


class CrosswalkPaintTest(unittest.TestCase):
    def test_four_approaches_keep_paint_on_the_road(self):
        near, far = CROSS_STREET_NEAR, CROSS_STREET_FAR
        middle = (near + far) / 2
        for half in (2.8, 4.3):
            shoulder = half + 1.45
            points = np.array(
                [
                    (0, near + 1.45, 0),
                    (0, far - 1.45, 0),
                    (-shoulder, middle, 0),
                    (shoulder, middle, 0),
                    (0, middle, 0),
                    (half + 0.05, near + 1.45, 0),
                    (shoulder, near - 0.1, 0),
                    (-shoulder, far + 0.1, 0),
                    (0.415, near + 1.45, 0),
                ]
            )
            asphalt = np.full(points.shape, 65, dtype=np.uint8)
            painted = CrosswalkPaint(487, half).color(asphalt, points)
            self.assertTrue(np.all(painted[:4] > asphalt[:4]))
            np.testing.assert_array_equal(painted[4:], asphalt[4:])

    def test_world_coordinate_wear_limits_edge_opacity(self):
        center = CROSS_STREET_NEAR + 1.45
        points = np.array(((0, center, 0), (0.21, center, 0), (0.28, center, 0)))
        asphalt = np.full(points.shape, 85, dtype=np.uint8)
        paint = CrosswalkPaint(487, 4.3)
        shaded = paint.color(asphalt, points)
        np.testing.assert_array_equal(
            shaded, CrosswalkPaint(487, 4.3).color(asphalt, points)
        )
        self.assertGreater(shaded[0, 0], shaded[1, 0])
        self.assertGreater(shaded[1, 0], shaded[2, 0])
        self.assertEqual(shaded[2, 0], 85)

    def test_distant_stripes_contribute_when_a_pixel_center_misses_the_paint(self):
        points = np.array(((0, CROSS_STREET_NEAR + 0.15, 0),))
        asphalt = np.full(points.shape, 85, dtype=np.uint8)
        paint = CrosswalkPaint(487, 2.8)
        np.testing.assert_array_equal(paint.color(asphalt, points), asphalt)
        broad = paint.color(asphalt, points, np.array(((0.11, 1.14),)))
        self.assertTrue(np.all(broad > asphalt))
