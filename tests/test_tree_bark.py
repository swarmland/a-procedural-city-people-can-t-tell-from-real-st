import unittest

import numpy as np

from render_street import Camera, StreetTrees, build, tree_bark_tone


class TreeBarkTest(unittest.TestCase):
    def test_ridges_are_continuous_at_trunk_center_and_fade_at_distance(self):
        offsets = np.array((-0.06, -1e-6, 0, 1e-6, 0.06))
        gaps = np.column_stack(
            (offsets, np.zeros(len(offsets)), np.zeros(len(offsets)))
        )
        rays = np.tile((0, 1, 0), (len(offsets), 1))
        points = np.column_stack(
            (offsets, np.full(len(offsets), 17), np.full(len(offsets), 1.47))
        )
        axis = np.array((0, 0, 1))
        near = tree_bark_tone(
            axis, 0.13, gaps, rays, points, np.full(len(offsets), 0.002)
        )
        far = tree_bark_tone(axis, 0.13, gaps, rays, points, np.full(len(offsets), 1))
        self.assertGreater(np.ptp(near), 0.06)
        self.assertLess(np.ptp(near[1:4]), 1e-4)
        np.testing.assert_array_equal(far, np.ones(len(offsets)))

    def test_optional_tree_color_keeps_the_original_depth_and_shadow(self):
        half, block = build(769, False)
        trees = StreetTrees(769, half, block, None, leaf_on=True)
        camera = Camera(
            half,
            10,
            height=1.42,
            pitch=-6,
            horizontal_fov=62,
            along=14.4,
            sidewalk="right",
        )
        shape = camera.rays.shape[:2]
        old_frame = np.zeros((*shape, 3), dtype=np.uint8)
        bark_frame = old_frame.copy()
        old_depth = np.full(shape, np.inf)
        bark_depth = old_depth.copy()
        receivers = np.array(((0, 15, 0), (4, 15, 0.14), (5, 18, 0.14)))
        shadow = trees.shadow_mask(receivers)
        trees.draw(camera, old_frame, old_depth)
        trees.draw(camera, bark_frame, bark_depth, bark=True)
        self.assertGreater(np.count_nonzero((old_frame != bark_frame).any(axis=2)), 200)
        np.testing.assert_array_equal(bark_depth, old_depth)
        np.testing.assert_array_equal(trees.shadow_mask(receivers), shadow)
