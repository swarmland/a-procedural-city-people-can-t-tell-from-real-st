import unittest

import numpy as np

from render_street import ParkedBicycles, StreetTrees, StreetUtilities, build


class ParkedBicyclesTest(unittest.TestCase):
    def test_bikes_are_grounded_and_clear_of_existing_sidewalk_objects(self):
        for seed, narrow in ((829, False), (839, True)):
            with self.subTest(seed=seed, narrow=narrow):
                half, block = build(
                    seed,
                    narrow,
                    varied_stoops=True,
                    front_gardens=True,
                    garden_fences=True,
                )
                utilities = StreetUtilities(seed, half, block, lamps=True)
                StreetTrees(seed, half, block, utilities, leaf_on=True)
                count = len(block.boxes)
                bicycles = ParkedBicycles(seed, half, block)
                self.assertEqual(len(block.boxes), count)
                self.assertEqual(len(bicycles.sites), 2)
                base_lows = np.array([low for low, _, _ in block.boxes])
                base_highs = np.array([high for _, high, _ in block.boxes])
                paving = [
                    (low, high)
                    for low, high, mat in block.boxes
                    if mat.name == "Sidewalk slabs"
                ]
                for (x, y), parts in zip(bicycles.sites, bicycles.bikes, strict=True):
                    tires, racks = [], []
                    for start, end, radius, _ in parts:
                        low, high = (
                            np.minimum(start, end) - radius,
                            np.maximum(start, end) + radius,
                        )
                        self.assertGreater(
                            np.min(abs(np.array((low[0], high[0])))), half
                        )
                        self.assertLess(
                            np.max(abs(np.array((low[0], high[0])))), half + 0.89
                        )
                        extent = np.minimum(base_highs, high) - np.maximum(
                            base_lows, low
                        )
                        self.assertFalse((extent > 1e-9).all(axis=1).any())
                        if radius == bicycles.tire and low[2] <= bicycles.deck + 1e-10:
                            tires.append(start if start[2] < end[2] else end)
                        if radius == 0.023 and low[2] <= bicycles.deck + 1e-10:
                            racks.append(start if start[2] < end[2] else end)
                    self.assertEqual(len(tires), 4)
                    self.assertEqual(len(racks), 2)
                    for point in tires + racks:
                        self.assertTrue(
                            any(
                                np.all(low[:2] <= point[:2])
                                and np.all(point[:2] <= high[:2])
                                and high[2] == bicycles.deck
                                for low, high in paving
                            )
                        )
                    start, end, _, _ = parts[-1]
                    self.assertAlmostEqual(start[0], x)
                    self.assertAlmostEqual(start[1], y - 0.10)
                    np.testing.assert_allclose(start[1:], end[1:])
                    rack_start, rack_end, _, _ = parts[-2]
                    self.assertTrue(
                        (np.minimum(rack_start, rack_end) - 1e-10 <= end).all()
                    )
                    self.assertTrue(
                        (end <= np.maximum(rack_start, rack_end) + 1e-10).all()
                    )
