import unittest

import numpy as np

from render_street import (
    CROSS_STREET_FAR,
    CROSS_STREET_NEAR,
    RoofShadows,
    StreetSigns,
    build,
)


class StreetSignsTest(unittest.TestCase):
    def test_seeded_posts_and_plates_fit_the_sidewalk_corners(self):
        last_names = None
        for narrow in (False, True):
            half, block = build(458, narrow, open_cross_street=True)
            start = len(block.boxes)
            signs = StreetSigns(458, half, block)
            self.assertEqual(len(set(signs.names)), 2)
            if last_names is not None:
                self.assertEqual(signs.names, last_names)
            last_names = signs.names
            sidewalks = [
                (low, high)
                for low, high, mat in block.boxes
                if mat.name == "Sidewalk slabs"
            ]
            shadows = {
                (tuple(low), tuple(high)) for low, high in RoofShadows(block).masses
            }
            posts = []
            for low, high, mat in block.boxes[start:]:
                self.assertTrue(low[0] > half or high[0] < -half)
                self.assertTrue(
                    high[1] < CROSS_STREET_NEAR or low[1] > CROSS_STREET_FAR
                )
                self.assertIn((tuple(low), tuple(high)), shadows)
                if mat.name == "Street sign post" and low[2] == 0.14:
                    posts.append(low)
                    self.assertTrue(
                        any(
                            np.all(walk_low[:2] <= low[:2])
                            and np.all(high[:2] <= walk_high[:2])
                            and low[2] == walk_high[2]
                            for walk_low, walk_high in sidewalks
                        )
                    )
                if mat.name in signs.labels:
                    self.assertGreater(low[2], 2.2)
            self.assertEqual(len(posts), 2)

    def test_each_plate_reads_left_to_right_from_both_faces(self):
        half, block = build(458, False, open_cross_street=True)
        signs = StreetSigns(458, half, block)
        for low, high, material in block.boxes:
            if material.name not in signs.labels:
                continue
            axis, texture = signs.labels[material.name]
            horizontal = 1 - axis
            u, v = np.meshgrid(
                np.linspace(0, 1, texture.shape[0]),
                np.linspace(0, 1, texture.shape[1]),
                indexing="ij",
            )
            shaded = np.full((u.size, 3), 75, dtype=np.uint8)
            expected = np.broadcast_to(75 + texture.ravel()[:, None] * 83, shaded.shape)
            for sign in (-1, 1):
                normal = np.eye(3)[axis] * sign
                right = np.cross(-normal, (0, 0, 1))[horizontal]
                points = np.tile(low, (u.size, 1))
                points[:, axis] = low[axis] if sign < 0 else high[axis]
                points[:, horizontal] += (high[horizontal] - low[horizontal]) * (
                    u.ravel() if right > 0 else 1 - u.ravel()
                )
                points[:, 2] = high[2] - v.ravel() * (high[2] - low[2])
                painted = signs.color(shaded, points, material, low, high, axis, sign)
                np.testing.assert_allclose(painted, expected, atol=1.01, rtol=0)
