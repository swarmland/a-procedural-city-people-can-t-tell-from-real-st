import unittest
from itertools import pairwise

import numpy as np

from parked_cars import ParkedCars, car_mesh
from render_street import Camera


class ParkedCarsTest(unittest.TestCase):
    def test_narrow_parking_stays_inside_the_road_with_wheels_on_ground(self):
        for seed in (229, 235):
            with self.subTest(seed=seed):
                half = 2.8
                parking = ParkedCars(seed, half)
                self.assertEqual(len(parking.sites), 4)
                self.assertEqual(len({np.sign(site.x) for site in parking.sites}), 1)
                for site in parking.sites:
                    outer = abs(site.x) + site.width / 2
                    inner = abs(site.x) - site.width / 2
                    self.assertLess(outer, half - 0.1)
                    self.assertGreater(half + inner, 3.4)
                    self.assertGreater(site.y - site.length / 2, 5.0)

                    mesh = car_mesh(site.width, site.length, (120, 130, 140))
                    rubber = np.concatenate(
                        [triangle for triangle, color in mesh if color == (34, 33, 32)]
                    )
                    contacts = rubber[np.isclose(rubber[:, 2], 0)]
                    self.assertEqual(
                        {(np.sign(x), np.sign(y)) for x, y, _ in contacts},
                        {(-1, -1), (-1, 1), (1, -1), (1, 1)},
                    )
                    points = np.concatenate([triangle for triangle, _ in mesh])
                    self.assertLessEqual(np.abs(points[:, 0]).max(), site.width / 2)
                    self.assertGreaterEqual(points[:, 2].min(), -1e-9)
                for first, second in pairwise(parking.sites):
                    self.assertGreater(
                        second.y - first.y, (first.length + second.length) / 2 + 0.1
                    )

    def test_vehicle_mesh_respects_nearer_scene_depth(self):
        half = 4.3
        parking = ParkedCars(229, half)
        camera = Camera(half, 30)
        frame = np.zeros((camera.height, camera.width, 3), dtype=np.uint8)
        depth = np.full(frame.shape[:2], np.inf)
        parking.draw(camera, frame, depth)
        self.assertGreater(np.count_nonzero(frame), 500)
        blocked_frame = np.zeros_like(frame)
        blocked_depth = np.full_like(depth, 0.03)
        parking.draw(camera, blocked_frame, blocked_depth)
        self.assertFalse(blocked_frame.any())
        self.assertTrue(np.all(blocked_depth == 0.03))

    def test_contact_shadows_are_local_to_the_parked_car(self):
        parking = ParkedCars(229, 4.3)
        site = parking.sites[0]
        points = np.array(
            (
                (site.x, site.y, 0),
                (site.x, site.y + site.length * 0.49, 0),
                (site.x, site.y + site.length, 0),
            )
        )
        road = np.full((3, 3), 100, dtype=np.uint8)
        result = parking.shade_road(road, points)
        self.assertEqual(result[0, 0], 60)
        self.assertGreater(result[1, 0], 60)
        self.assertLess(result[1, 0], 100)
        np.testing.assert_array_equal(result[2], road[2])
