import unittest

import numpy as np

from parked_cars import CABIN_PROFILES, ParkedCars, cabin_rings, car_mesh


class SideMirrorsTest(unittest.TestCase):
    def test_stems_enter_the_body_and_rear_glass_faces_outward(self):
        for width, length in ((1.62, 3.84), (1.79, 4.25)):
            for profile in CABIN_PROFILES:
                with self.subTest(width=width, length=length, profile=profile):
                    cabin = cabin_rings(width, length, profile)
                    old = car_mesh(
                        width, length, (113, 53, 47), cabin=cabin, bumper_details=True
                    )
                    new = car_mesh(
                        width,
                        length,
                        (113, 53, 47),
                        cabin=cabin,
                        bumper_details=True,
                        side_mirrors=True,
                    )
                    parts = new[len(old) :]
                    self.assertGreater(len(parts), 0)
                    for side in (-1, 1):
                        assembly = [
                            (triangle, rgb)
                            for triangle, rgb in parts
                            if side * triangle[0][0] > 0
                        ]
                        points = np.concatenate([triangle for triangle, _ in assembly])
                        self.assertAlmostEqual(
                            max(abs(points[:, 0])), width / 2 + 0.105
                        )
                        stems = points[points[:, 2] < 0.819]
                        panel = width / 2 * (0.97 - (stems[:, 2] - 0.76))
                        self.assertTrue((abs(stems[:, 0]) < panel).any())
                        self.assertTrue((abs(stems[:, 0]) > panel).any())
                        glass = [
                            triangle
                            for triangle, rgb in assembly
                            if rgb == (115, 128, 131)
                        ]
                        self.assertEqual(len(glass), 8)
                        glass_vertices = {
                            tuple(vertex) for triangle in glass for vertex in triangle
                        }
                        rim_vertices = {
                            tuple(vertex)
                            for triangle, rgb in assembly
                            if rgb == (44, 46, 47)
                            for vertex in triangle
                        }
                        self.assertEqual(len(glass_vertices & rim_vertices), 8)
                        for triangle in glass:
                            normal = np.cross(
                                triangle[1] - triangle[0], triangle[2] - triangle[0]
                            )
                            self.assertGreater(normal[1], 0)

    def test_world_mirrors_keep_old_parking_and_vehicle_geometry(self):
        for seed, half in ((653, 4.3), (673, 2.8)):
            baseline = ParkedCars(seed, half, varied=True, bumper_details=True)
            detailed = ParkedCars(
                seed, half, varied=True, bumper_details=True, side_mirrors=True
            )
            self.assertEqual(baseline.sites, detailed.sites)
            np.testing.assert_array_equal(
                baseline.shadow_masses, detailed.shadow_masses
            )
            cars = len(detailed.sites)
            old_size = len(baseline.triangles) // cars
            new_size = len(detailed.triangles) // cars
            for i in range(cars):
                old = baseline.triangles[i * old_size : (i + 1) * old_size]
                new = detailed.triangles[i * new_size : (i + 1) * new_size]
                for (a, color), (b, new_color) in zip(old, new[:old_size], strict=True):
                    np.testing.assert_array_equal(a, b)
                    self.assertEqual(color, new_color)
                vertices = np.concatenate([triangle for triangle, _ in new[old_size:]])
                self.assertLessEqual(abs(vertices[:, 0]).max(), half - 0.055 + 1e-10)
                self.assertGreaterEqual(abs(vertices[:, 0]).min(), half - 2.055)
