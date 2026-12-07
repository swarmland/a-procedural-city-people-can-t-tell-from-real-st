import unittest

import numpy as np

from render_street import (
    BRICK_COURSE,
    BRICK_WIDTH,
    MORTAR_BED,
    MORTAR_HEAD,
    Camera,
    mortar_coverage,
)


class BrickFilterTest(unittest.TestCase):
    def test_close_footprints_resolve_staggered_head_and_bed_joints(self):
        along = np.array([0.003, 0.003, 0.108, 0.108, 0.050])
        height = np.array([0.030, 0.103, 0.030, 0.103, 0.002])
        np.testing.assert_allclose(
            mortar_coverage(along, height, 0.001, 0.001), [1, 0, 0, 1, 1], atol=1e-12
        )

    def test_whole_periods_average_to_the_physical_mortar_fraction(self):
        bed = MORTAR_BED / BRICK_COURSE
        average = bed + (1 - bed) * MORTAR_HEAD
        centers = np.array([-3.718, -0.03, 0.0, 2.216, 21.86])
        np.testing.assert_allclose(
            mortar_coverage(centers, centers[::-1], 4 * BRICK_WIDTH, 8 * BRICK_COURSE),
            average,
            atol=1e-12,
        )

    def test_footprint_matches_finite_differences_on_both_vertical_planes(self):
        camera = Camera(4.3, 56)
        offset = 1e-4
        rays = camera.rays[400, 900:903]
        for axis, plane in ((0, 6.65), (1, 8.75)):
            with self.subTest(axis=axis):

                def project(directions, axis=axis, plane=plane):
                    travel = (plane - camera.eye[axis]) / directions[:, axis]
                    return camera.eye + travel[:, None] * directions

                dx = camera.right * offset / camera.focal
                dy = camera.up * offset / camera.focal
                measured = (
                    abs(project(rays + dx) - project(rays - dx))
                    + abs(project(rays + dy) - project(rays - dy))
                ) / (2 * offset)
                width, height = camera.brick_footprint(
                    rays, (plane - camera.eye[axis]) / rays[:, axis], axis
                )
                np.testing.assert_allclose(width, measured[:, 1 - axis], rtol=1e-6)
                np.testing.assert_allclose(height, measured[:, 2], rtol=1e-6)
