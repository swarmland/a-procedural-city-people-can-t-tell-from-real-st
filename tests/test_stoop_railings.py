import unittest

import numpy as np

from render_street import SUN, Camera, build


class StoopRailingsTest(unittest.TestCase):
    def test_rails_follow_tread_height_and_clear_the_door_width(self):
        for narrow in (False, True):
            for varied in (False, True):
                _, block = build(
                    431,
                    narrow,
                    varied_stoops=varied,
                    front_gardens=True,
                    stoop_railings=True,
                )
                treads = [
                    (low, high)
                    for low, high, mat in block.boxes
                    if mat.name == "Limestone" and high[0] - low[0] > 0.25
                ]
                pairs = []
                for start, end, radius in block.railings.segments:
                    if radius == block.railings.rail_radius:
                        self.assertGreater(end[2], start[2])
                        pairs.append((start, end))
                        continue
                    self.assertEqual(tuple(start[:2]), tuple(end[:2]))
                    under_post = [
                        high[2]
                        for low, high in treads
                        if np.all(low[:2] < start[:2]) and np.all(start[:2] < high[:2])
                    ]
                    self.assertAlmostEqual(start[2], max(under_post))
                self.assertGreater(len(pairs), 10)
                for (first, _), (second, _) in zip(
                    pairs[::2], pairs[1::2], strict=True
                ):
                    width = second[1] - first[1] - 2 * block.railings.rail_radius
                    self.assertGreaterEqual(width, 0.94)

    def test_rails_respect_nearer_geometry(self):
        for narrow in (False, True):
            half, block = build(431, narrow, stoop_railings=True)
            camera = Camera(half, 74)
            frame = np.zeros((camera.height, camera.width, 3), np.uint8)
            depth = np.full(frame.shape[:2], np.inf)
            block.railings.draw(camera, frame, depth, SUN)
            self.assertGreater(np.count_nonzero(frame), 250)
            frame[:] = 0
            depth[:] = 0.03
            block.railings.draw(camera, frame, depth, SUN)
            self.assertFalse(frame.any())
            self.assertTrue((depth == 0.03).all())
