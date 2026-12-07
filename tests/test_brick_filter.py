import unittest
from itertools import pairwise

import numpy as np

from render_street import (
    BRICK_COURSE,
    BRICK_WIDTH,
    MORTAR_BED,
    MORTAR_HEAD,
    Camera,
    build,
    mortar_coverage,
    shade,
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

    def test_painted_rowhouses_keep_entire_lots_and_existing_trim(self):
        options = {
            "recessed_windows": True,
            "brick_window_arches": True,
            "front_gardens": True,
            "varied_rooflines": True,
        }
        for seed, narrow in ((1515, False), (1529, True)):
            with self.subTest(narrow=narrow):
                _, base = build(seed, narrow, **options)
                _, painted = build(seed, narrow, painted_rowhouses=True, **options)
                for old, new in zip(base.boxes, painted.boxes, strict=True):
                    np.testing.assert_array_equal(old[:2], new[:2])
                    if old[2] != new[2]:
                        self.assertTrue(old[2].name.startswith("Brick "))
                        self.assertTrue(new[2].brick)
                        self.assertTrue(new[2].name.startswith("Painted brick "))
                self.assertEqual(base.brick_arches.keys(), painted.brick_arches.keys())

                for side in (-1, 1):
                    walls = [
                        (low, high, material)
                        for low, high, material in painted.shadow_envelopes
                        if low[0] * side > 0
                        and material.name.startswith(("Brick ", "Painted brick "))
                    ]
                    selected = [
                        mat.name.startswith("Painted brick ") for _, _, mat in walls
                    ]
                    self.assertGreater(sum(selected), 0)
                    self.assertLess(sum(selected), len(walls) / 2)
                    self.assertFalse(any(a and b for a, b in pairwise(selected)))
                    for (lo, hi, material), changed in zip(
                        walls, selected, strict=True
                    ):
                        if not changed:
                            continue
                        segments = [
                            new
                            for low, high, new in painted.frontages[side]
                            if new.brick
                            and lo[1] - 1e-8 <= low[1]
                            and high[1] <= hi[1] + 1e-8
                            and high[2] <= hi[2] + 1e-8
                            and new.name != "Chimney masonry"
                        ]
                        self.assertGreater(len(segments), 1)
                        self.assertTrue(
                            all(segment == material for segment in segments)
                        )

    def test_painted_mortar_retains_the_paint_hue_with_and_without_filtering(self):
        half, block = build(1515, False, painted_rowhouses=True)
        materials = {
            mat for _, _, mat in block.boxes if mat.name.startswith("Painted brick ")
        }
        self.assertEqual(len(materials), 3)
        # A brick center and its bed joint at the same horizontal position.
        points = np.array(
            (
                (half + 2.35, 0.1, 1.5 * BRICK_COURSE),
                (half + 2.35, 0.1, BRICK_COURSE + MORTAR_BED / 2),
            )
        )
        for mat in materials:
            for footprint in (None, (np.full(2, 0.001), np.full(2, 0.001))):
                with self.subTest(finish=mat.name, footprint=footprint is not None):
                    rgb = shade(mat, points, 0, -1, half, brick_footprint=footprint)
                    self.assertTrue(np.all(rgb[0] > rgb[1]))
                    linear = (rgb / 255) ** 2.2
                    hue = linear / linear.sum(axis=1)[:, None]
                    np.testing.assert_allclose(hue[0], hue[1], atol=0.008, rtol=0)
