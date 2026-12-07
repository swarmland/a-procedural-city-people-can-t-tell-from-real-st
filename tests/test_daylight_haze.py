import unittest

import numpy as np

from render_street import apply_daylight_haze, sky_color


class DaylightHazeTest(unittest.TestCase):
    def test_surface_colors_approach_the_horizon_and_nearby_pixels_stay_exact(self):
        colors = np.array(((38, 79, 23), (248, 239, 255)), dtype=np.uint8)
        frame = np.repeat(colors[:, None], 6, axis=1)
        original = frame.copy()
        depth = np.tile((5, 27, 62, 140, 350, np.inf), (2, 1))
        rays = np.broadcast_to((0, 1, 0), frame.shape)
        original_depth = depth.copy()

        apply_daylight_haze(frame, depth, rays)

        np.testing.assert_array_equal(frame[:, (0, 1, 5)], original[:, (0, 1, 5)])
        np.testing.assert_array_equal(depth, original_depth)
        differences = np.abs(frame[:, :5].astype(int) - sky_color(0))
        self.assertTrue((np.diff(differences, axis=1) <= 0).all())
        self.assertTrue((differences[:, 4] < differences[:, 2]).all())

    def test_equal_world_distances_match_for_different_ray_lengths(self):
        frame = np.full((1, 3, 3), (61, 56, 48), np.uint8)
        depth = np.array([[100, 50, 20]])
        rays = np.array([[(0, 1, 0), (0, 2, 0), (3, 4, 0)]])
        apply_daylight_haze(frame, depth, rays)
        self.assertTrue((frame > (61, 56, 48)).all())
        np.testing.assert_array_equal(frame[0, 0], frame[0, 1])
        np.testing.assert_array_equal(frame[0, 0], frame[0, 2])
