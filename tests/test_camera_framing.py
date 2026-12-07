import math
import unittest
from itertools import product

import numpy as np

from render_street import Camera


class CameraFramingTest(unittest.TestCase):
    def test_custom_pitch_and_fov_follow_world_axes(self):
        heading = math.radians(41)
        pitch = math.radians(12)
        half_fov = math.radians(47.5)
        camera = Camera(2.8, 41, height=0.9, pitch=12, horizontal_fov=95)
        forward = np.array(
            (
                math.cos(pitch) * math.sin(heading),
                math.cos(pitch) * math.cos(heading),
                math.sin(pitch),
            )
        )
        np.testing.assert_allclose(camera.eye, (-3.8, 0, 0.9))
        np.testing.assert_allclose(camera.forward, forward)
        center = camera.rays[404:406, 719:721].mean(axis=(0, 1))
        np.testing.assert_allclose(center, forward)
        right_ray = camera.rays[404:406, -1].mean(axis=0)
        expected = math.atan(math.tan(half_fov) * (1 - 1 / camera.width))
        self.assertAlmostEqual(
            np.dot(right_ray / np.linalg.norm(right_ray), forward), math.cos(expected)
        )
        self.assertAlmostEqual(
            camera.sky_direction_z[404, -1],
            camera.rays[404, -1, 2] / np.linalg.norm(camera.rays[404, -1]),
        )

    def test_projected_box_contains_corner_rays_for_tilted_view(self):
        camera = Camera(4.3, 63, height=2.2, pitch=-15, horizontal_fov=40)
        center = camera.eye + 9 * camera.forward
        low = center - (0.35, 0.45, 0.68)
        high = center + (0.35, 0.45, 0.68)
        rows, cols = camera.bounds(low, high)
        for point in product(*zip(low, high, strict=True)):
            displacement = point - camera.eye
            depth = displacement @ camera.forward
            col = (
                camera.width / 2 + camera.focal * (displacement @ camera.right) / depth
            )
            row = camera.height / 2 - camera.focal * (displacement @ camera.up) / depth
            self.assertTrue(rows.start <= row <= rows.stop)
            self.assertTrue(cols.start <= col <= cols.stop)
            corresponding_ray = (
                camera.forward
                + (col - camera.width / 2) / camera.focal * camera.right
                - (row - camera.height / 2) / camera.focal * camera.up
            )
            np.testing.assert_allclose(depth * corresponding_ray, displacement)

    def test_invalid_and_nonfinite_values_fail_before_ray_construction(self):
        for key, value in [
            ("height", 0.89),
            ("height", math.nan),
            ("pitch", -15.01),
            ("pitch", math.inf),
            ("horizontal_fov", 95.01),
            ("horizontal_fov", math.nan),
        ]:
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                Camera(4.3, 57, **{key: value})
