import unittest

import numpy as np

from render_street import WINDOW_INTERIOR, Block, FacadeReflections, WindowShades


class WindowShadesTest(unittest.TestCase):
    def test_backing_has_parallax_and_leaves_short_door_panes_clear(self):
        low = np.array((4, 0, 0))
        high = np.array((4.02, 1, 1.5))
        points = np.array(((4, 0.05, 1.45), (4, 0.50, 1.45), (4, 0.05, 0.15)))
        front = np.array((0, 0.05, 1.45))
        oblique = np.array((0, 2, 1.45))
        shades = WindowShades(446)
        frontal = shades.backing(points, front, low, high)
        angled = shades.backing(points, oblique, low, high)
        np.testing.assert_array_equal(
            frontal, WindowShades(446).backing(points, front, low, high)
        )
        self.assertGreater(frontal[0, 0], 0.08)
        np.testing.assert_array_equal(angled[0], WINDOW_INTERIOR)
        self.assertGreater(angled[1, 0], 0.08)
        np.testing.assert_array_equal(frontal[2], WINDOW_INTERIOR)
        self.assertIsNone(shades.backing(points[:1], front, low, (4.02, 1, 0.73)))
        self.assertIsNone(WindowShades(444).backing(points, front, low, high))

    def test_transmitted_backing_still_blends_with_reflected_light(self):
        glazing = FacadeReflections(Block(), 4)
        glazing.density = 1
        glazing.elevations[-1] = (0, np.full((8, 16, 3), 0.16))
        points = np.array(((4, 1, 2), (4, 3, 2)))
        eye = np.array((-4, 1, 2))
        backing = np.full(points.shape, 0.11)
        fore_angle = np.abs(points[:, 0] - eye[0]) / np.linalg.norm(
            points - eye, axis=1
        )
        fresnel = (0.04 + 0.96 * (1 - fore_angle) ** 5)[:, None]
        expected = np.uint8(
            (0.16 * fresnel + (1 - fresnel) * backing) ** (1 / 2.2) * 255
        )
        np.testing.assert_array_equal(
            glazing.color(points, eye, -1, backing=backing), expected
        )
        self.assertTrue(np.all(glazing.color(points, eye, -1) < expected))
