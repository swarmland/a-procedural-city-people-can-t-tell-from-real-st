import unittest

import numpy as np

from render_street import Camera, RoofShadows, StopSigns, StreetSigns, build


class StopSignsTest(unittest.TestCase):
    def test_posts_fit_existing_sidewalk_and_keep_original_corner_geometry(self):
        for narrow in (False, True):
            with self.subTest(narrow=narrow):
                half, block = build(
                    1451, narrow, curb_ramps=True, corner_storefront=True
                )
                StreetSigns(1451, half, block)
                original = block.boxes[:]
                ramps = block.curb_ramps[:]
                shadows = RoofShadows(block).masses[:]
                stops = StopSigns(half, block)
                self.assertEqual(block.curb_ramps, ramps)
                self.assertEqual(len(block.boxes) - len(original), 2)
                for before, after in zip(original, block.boxes):
                    self.assertIs(before, after)
                for before, after in zip(shadows, RoofShadows(block).masses):
                    np.testing.assert_array_equal(before, after)
                self.assertEqual([facing for facing, _, _ in stops.faces], [-1, 1])

                for (_, low, high), (post_low, post_high, _) in zip(
                    stops.faces, block.boxes[-2:], strict=True
                ):
                    self.assertEqual(post_low[2], 0.14)
                    self.assertTrue(
                        any(
                            mat.name == "Sidewalk slabs"
                            and hi[2] == post_low[2]
                            and np.all(lo[:2] <= post_low[:2])
                            and np.all(hi[:2] >= post_high[:2])
                            for lo, hi, mat in original
                        )
                    )
                    overlap = np.minimum(high, post_high) - np.maximum(low, post_low)
                    self.assertTrue((overlap > 0).all())
                    for ramp in ramps:
                        first, last = sorted((ramp.road_y, ramp.sidewalk_y))
                        gap = max(post_low[1] - last, first - post_high[1])
                        self.assertGreater(gap, 0.45)

    def test_opposite_red_faces_read_the_same_and_backs_stay_plain(self):
        half, block = build(1451, False, curb_ramps=True)
        stops = StopSigns(half, block)

        def crop(face, from_front):
            toward, low, high = face
            sign = toward if from_front else -toward
            camera = Camera(half, 0 if sign < 0 else 180, pitch=0, horizontal_fov=46)
            # Use a centered probe for each face, including the far approach.
            camera.eye = (low + high) / 2 + (0, sign * 5, 0)
            depth = np.full(camera.rays.shape[:2], np.inf)
            frame = np.zeros(camera.rays.shape, np.uint8)
            stops.draw(camera, frame, depth, np.array((0, sign * 0.60, 0.80)))
            return frame[301:509, 616:824]

        first, second = (crop(face, True) for face in stops.faces)
        np.testing.assert_array_equal(first, second)
        center = first[71:137, 44:164]
        self.assertTrue(((center[..., 0] > 140) & (center[..., 1] < 75)).any())
        self.assertTrue((center[..., 1] > 155).any())
        back = crop(stops.faces[1], False)
        metal = back[np.any(back > 0, axis=2)]
        self.assertGreater(len(metal), 1000)
        self.assertEqual(len(np.unique(metal, axis=0)), 1)
