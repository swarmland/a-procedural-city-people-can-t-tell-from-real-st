import unittest

import numpy as np

from render_street import CROSS_STREET_FAR, MarketDisplay, build, face_label_opacity


class CornerStorefrontTest(unittest.TestCase):
    def test_only_one_existing_ground_floor_is_adapted(self):
        for seed in (812, 813):
            for narrow in (False, True):
                with self.subTest(seed=seed, narrow=narrow):
                    opts = {"recessed_windows": True, "curb_ramps": True}
                    half, old = build(seed, narrow, **opts)
                    _, shop = build(seed, narrow, corner_storefront=True, **opts)
                    side = -1 if seed % 2 else 1
                    center = side * (half + 4.85)
                    frontage = CROSS_STREET_FAR + 2.35
                    expected = []
                    removed = []
                    for low, high, material in old.boxes:
                        if (
                            low[0] > center - 2.49
                            and high[0] < center + 2.49
                            and low[1] < frontage
                            and high[1] <= frontage + 1e-8
                            and high[2] < 3
                            and (
                                material.name.startswith("Distant ")
                                or material.name == "Limestone"
                            )
                        ):
                            removed.append(material.name)
                        else:
                            expected.append((tuple(low), tuple(high), material))
                    self.assertEqual(len(removed), 12)
                    storefront = []
                    unchanged = []
                    for low, high, material in shop.boxes:
                        if material.name.startswith("Storefront "):
                            storefront.append((low, high, material))
                        else:
                            unchanged.append((tuple(low), tuple(high), material))
                    self.assertEqual(unchanged, expected)
                    self.assertEqual(
                        sum(
                            mat.name == "Storefront fascia" for _, _, mat in storefront
                        ),
                        1,
                    )
                    self.assertEqual(shop.curb_ramps, old.curb_ramps)
                    for low, high, _ in storefront:
                        self.assertGreater(low[0], center - 2.49)
                        self.assertLess(high[0], center + 2.49)
                        self.assertGreaterEqual(low[1] - CROSS_STREET_FAR, 2)
                        self.assertLess(high[2], 2.50)
                    frame, threshold = storefront[:2]
                    self.assertAlmostEqual(frame[1][1] - frontage, 0.002)
                    self.assertAlmostEqual(threshold[1][2], frame[0][2])
                    self.assertEqual(threshold[0][2], 0.14)

    def test_the_fascia_faces_the_street_in_reading_order(self):
        _, block = build(812, False, corner_storefront=True)
        low, high, _ = next(
            box for box in block.boxes if box[2].name == "Storefront fascia"
        )
        bitmap = block.storefront_label
        u, v = np.meshgrid(
            np.linspace(0, 1, bitmap.shape[0]),
            np.linspace(0, 1, bitmap.shape[1]),
            indexing="ij",
        )
        points = np.column_stack(
            (
                low[0] + (high[0] - low[0]) * u.ravel(),
                np.full(u.size, low[1]),
                high[2] - (high[2] - low[2]) * v.ravel(),
            )
        )
        opacity = face_label_opacity(points, bitmap, low, high, 1, -1)
        np.testing.assert_allclose(opacity.ravel(), bitmap.ravel(), atol=1e-11, rtol=0)
        self.assertGreater(opacity.max(), 0.95)

    def test_display_panes_show_recessed_objects_from_both_sidewalks(self):
        for seed, narrow in ((812, False), (813, True)):
            with self.subTest(narrow=narrow):
                half, block = build(seed, narrow, market_awning=True)
                eyes = np.array(((-half - 1, 116, 1.65), (half + 1, 116, 1.65)))
                glazing = [
                    index
                    for index, (_, _, material) in enumerate(block.boxes)
                    if material.name == "Storefront display glass"
                ]
                self.assertEqual(block.storefront_display, glazing[1:])
                self.assertEqual(len(block.storefront_display), 2)
                for bay, index in enumerate(block.storefront_display):
                    low, high, _ = block.boxes[index]
                    display = MarketDisplay(seed, bay, low, high)
                    shifts = []
                    for front, back, color in display.objects:
                        if back[2] - front[2] < 0.1:
                            continue  # Shelf boards are thinner than the packages.
                        center = low + (front + back) / 2
                        center[1] = low[1] + front[1]
                        rays = center - eyes
                        pane = (
                            center - rays * ((center[1] - low[1]) / rays[:, 1])[:, None]
                        )
                        if not np.all((low <= pane + 1e-12) & (pane <= high + 1e-12)):
                            continue
                        if not np.allclose(display.interior(pane, rays), color):
                            continue  # A nearer package can hide this one.
                        fixed_pane = pane[:1]
                        if np.allclose(
                            display.interior(fixed_pane, fixed_pane - eyes[1]), color
                        ):
                            continue
                        shifts.append(abs(pane[0, 0] - pane[1, 0]))
                        self.assertTrue(
                            np.all(
                                display.color(pane, rays, True)
                                < display.color(pane, rays, False)
                            )
                        )
                    self.assertGreater(max(shifts, default=0), 0.1)
