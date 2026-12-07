import unittest

import numpy as np

from parked_cars import CABIN_PROFILES, ParkedCars, cabin_rings, car_mesh


class BumperDetailsTest(unittest.TestCase):
    def test_faces_fit_the_center_of_the_existing_bumpers(self):
        paint = (113, 53, 47)
        for width, length in ((1.62, 3.84), (1.79, 4.25)):
            for profile in CABIN_PROFILES:
                with self.subTest(width=width, length=length, profile=profile):
                    cabin = cabin_rings(width, length, profile)
                    plain = car_mesh(width, length, paint, cabin=cabin)
                    detailed = car_mesh(
                        width, length, paint, cabin=cabin, bumper_details=True
                    )
                    self.assertGreater(len(detailed), len(plain))
                    partition = {-1: [], 1: []}
                    for triangle, _ in detailed[len(plain) :]:
                        x, y, z = triangle.T
                        side = int(np.sign(y[0]))
                        partition[side].append(triangle)
                        self.assertTrue(np.all(np.sign(y) == side))
                        self.assertLess(np.max(np.abs(x)), 0.31 * width - 0.095)
                        self.assertTrue(np.all((0.51 < z) & (z < 0.76)))
                        surface = length / 2 * (1 - 0.04 * (z - 0.51) / 0.25)
                        offset = abs(y) - surface
                        self.assertTrue(np.all((0.0025 < offset) & (offset < 0.0055)))
                        normal = np.cross(
                            triangle[1] - triangle[0], triangle[2] - triangle[0]
                        )
                        self.assertGreater(normal[1] * side, 0)
                    self.assertTrue(all(partition.values()))

    def test_new_faces_leave_original_world_mesh_and_parking_intact(self):
        for seed, half in ((653, 4.3), (673, 2.8)):
            for varied in (False, True):
                with self.subTest(seed=seed, half=half, varied=varied):
                    base = ParkedCars(seed, half, varied=varied)
                    detailed = ParkedCars(
                        seed, half, varied=varied, bumper_details=True
                    )
                    self.assertEqual(base.sites, detailed.sites)
                    np.testing.assert_array_equal(
                        base.shadow_masses, detailed.shadow_masses
                    )
                    count = len(base.sites)
                    base_size = len(base.triangles) // count
                    detail_size = len(detailed.triangles) // count
                    for i in range(count):
                        initial = base.triangles[i * base_size : (i + 1) * base_size]
                        prefixed = detailed.triangles[
                            i * detail_size : i * detail_size + base_size
                        ]
                        for (old, color), (new, new_color) in zip(
                            initial, prefixed, strict=True
                        ):
                            np.testing.assert_array_equal(new, old)
                            self.assertEqual(new_color, color)
