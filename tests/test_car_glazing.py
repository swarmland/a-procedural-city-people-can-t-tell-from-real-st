import unittest

import numpy as np

from parked_cars import CABIN_GLASS, ParkedCars, cabin_reflection
from render_street import Camera, sky_color


class CarGlazingTest(unittest.TestCase):
    def test_reflection_samples_expected_directions_and_favors_grazing_rays(self):
        recorded = []

        def sky(directions):
            recorded.append(directions.copy())
            return np.full((len(directions), 3), 210)

        rays = np.array(((0, -0.8, 0.6), (0, -0.2, np.sqrt(0.96)), (0, -0.8, -0.6)))
        normal = np.array((0, 1, 0))
        base = np.array((42, 48, 52))
        colors = cabin_reflection(rays, normal, base, sky)
        np.testing.assert_allclose(recorded[0], rays * (1, -1, 1), atol=1e-14)
        self.assertTrue((colors[1] > colors[0]).all())
        self.assertTrue((colors[0] > colors[2]).all())
        np.testing.assert_array_equal(
            colors, cabin_reflection(2.7 * rays, -normal, base, sky)
        )

    def test_raster_keeps_every_non_glass_pixel_and_depth_unchanged(self):
        for seed, half, y, side in ((653, 4.3, 5.73, "left"), (673, 2.8, 3, "right")):
            with self.subTest(seed=seed):
                camera = Camera(half, 22, height=1.49, pitch=-8, along=y, sidewalk=side)
                cars = ParkedCars(seed, half, varied=True, bumper_details=True)
                mask_cars = ParkedCars(seed, half, varied=True, bumper_details=True)
                mask_cars.triangles = [
                    (triangle, (255, 0, 0) if rgb == CABIN_GLASS else (0, 0, 0))
                    for triangle, rgb in mask_cars.triangles
                ]
                shape = camera.rays.shape[:2]
                base = np.zeros((*shape, 3), dtype=np.uint8)
                changed, mask = base.copy(), base.copy()
                base_depth = np.full(shape, np.inf)
                changed_depth, mask_depth = base_depth.copy(), base_depth.copy()
                cars.draw(camera, base, base_depth)
                cars.draw(
                    camera,
                    changed,
                    changed_depth,
                    lambda directions: sky_color(directions[:, 2]),
                )
                mask_cars.draw(camera, mask, mask_depth)
                np.testing.assert_array_equal(changed_depth, base_depth)
                changed_pixels = (base != changed).any(axis=2)
                self.assertGreater(changed_pixels.sum(), 100)
                self.assertFalse((changed_pixels & (mask[:, :, 0] == 0)).any())
