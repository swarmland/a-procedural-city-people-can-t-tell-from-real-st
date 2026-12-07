import unittest

import numpy as np

from render_street import SUN, Camera, build


class GardenShrubsTest(unittest.TestCase):
    def test_seeded_clusters_fit_their_beds_without_changing_hardscape(self):
        for narrow in (False, True):
            _, original = build(480, narrow, front_gardens=True, varied_stoops=True)
            _, planted = build(480, narrow, garden_shrubs=True, varied_stoops=True)
            _, repeat = build(480, narrow, garden_shrubs=True, varied_stoops=True)
            self.assertEqual(
                [(tuple(low), tuple(high), mat) for low, high, mat in planted.boxes],
                [(tuple(low), tuple(high), mat) for low, high, mat in original.boxes],
            )
            beds = [
                (low, high)
                for low, high, mat in planted.boxes
                if mat.name == "Garden groundcover"
            ]
            self.assertGreater(len(planted.shrubs.leaves), 20)
            for index, (center, radii, rgb) in enumerate(planted.shrubs.leaves):
                for current, expected in zip(
                    (center, radii, rgb), repeat.shrubs.leaves[index], strict=True
                ):
                    np.testing.assert_array_equal(current, expected)
                contacts = [
                    high[2]
                    for low, high in beds
                    if np.all(center[:2] - radii[:2] > low[:2])
                    and np.all(center[:2] + radii[:2] < high[:2])
                ]
                self.assertEqual(len(contacts), 1)
                if index % 5 < 4:
                    self.assertLessEqual(center[2] - radii[2], contacts[0])
                self.assertGreater(center[2] + radii[2], contacts[0])

    def test_shrubs_respect_scene_occlusion(self):
        for narrow in (False, True):
            half, block = build(480, narrow, garden_shrubs=True)
            camera = Camera(half, 67)
            frame = np.zeros((camera.height, camera.width, 3), np.uint8)
            depth = np.full(frame.shape[:2], np.inf)
            block.shrubs.draw(camera, frame, depth, SUN)
            self.assertGreater(np.count_nonzero(frame), 300)
            frame[:] = 0
            depth[:] = 0.03
            block.shrubs.draw(camera, frame, depth, SUN)
            self.assertFalse(frame.any())
            self.assertTrue((depth == 0.03).all())
