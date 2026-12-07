import unittest
from unittest.mock import Mock

import numpy as np

from render_street import Block, DirectionalClouds, FacadeReflections, sky_color


class DirectionalCloudsTest(unittest.TestCase):
    def test_clouds_are_sparse_and_invariant_under_ray_scaling(self):
        azimuth = np.linspace(0, 2 * np.pi, 720, endpoint=False)
        directions = np.column_stack(
            (np.cos(azimuth), np.sin(azimuth), np.full(720, 0.4))
        )
        elevation = directions[:, 2] / np.linalg.norm(directions, axis=1)
        clouds = DirectionalClouds(401)
        result = clouds.color(directions)
        np.testing.assert_array_equal(result, DirectionalClouds(401).color(directions))
        np.testing.assert_allclose(
            result, clouds.color(directions * 7.2), rtol=0, atol=1e-12
        )
        covered = np.any(result > sky_color(elevation) + 0.3, axis=1)
        self.assertGreater(covered.mean(), 0.04)
        self.assertLess(covered.mean(), 0.55)

    def test_clouds_fade_to_clear_sky_near_the_horizon(self):
        directions = np.array(((1, 0.3, 0.02), (1, 0.3, 0), (1, 0.3, -0.1)))
        elevation = directions[:, 2] / np.linalg.norm(directions, axis=1)
        np.testing.assert_array_equal(
            DirectionalClouds(401).color(directions), sky_color(elevation)
        )

    def test_only_unobstructed_sky_reflections_sample_the_clouds(self):
        clear = FacadeReflections(Block(), 4)
        clouds = Mock(wraps=DirectionalClouds(401))
        cloudy = FacadeReflections(Block(), 4, clouds=clouds)
        for reflection in (clear, cloudy):
            reflection.density = 1
            reflection.elevations[-1] = (0, np.full((8, 2, 3), 0.14))

        eye = np.array((-4, 0, 1.79))
        window_points = np.array(((4, 10, 3), (4, 0, 1), (4, 0, 3)))
        output = cloudy.color(window_points, eye, -1)
        clouds.color.assert_called_once()
        np.testing.assert_array_equal(
            clouds.color.call_args.args[0], (window_points[:1] - eye) * (-1, 1, 1)
        )
        np.testing.assert_array_equal(
            output[1:], clear.color(window_points, eye, -1)[1:]
        )
