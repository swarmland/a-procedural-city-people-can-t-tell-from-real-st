import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
from PIL import Image, ImageFilter

import render_street


class MasonryWeatheringTest(unittest.TestCase):
    def test_wall_field_is_smooth_and_ground_darkening_is_stronger(self):
        weathering = render_street.MasonryWeathering(149)
        along = np.linspace(-10, 110, 1000)
        neutral = np.full((len(along), 3), 150, dtype=np.uint8)
        low = np.column_stack((np.ones_like(along), along, np.full_like(along, 0.2)))
        high = low.copy()
        high[:, 2] = 3.5
        low_color = weathering.color(neutral, low, 0)
        high_color = weathering.color(neutral, high, 0)
        self.assertLess(low_color.mean(), high_color.mean() - 5)
        self.assertGreater(high_color.max() - high_color.min(), 10)
        samples = np.array([0.999999, 1.000001])
        values = weathering.sample(weathering.fields[0], samples, np.full(2, 0.4))
        self.assertAlmostEqual(values[0], values[1], places=8)

    def test_only_visible_vertical_brick_changes(self):
        def brick_mask(material, points, axis, _sign, _half):
            value = 255 if material.brick and axis < 2 else 0
            return np.full((len(points), 3), value, dtype=np.uint8)

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            before, after, mask = (
                root / f"{name}.png" for name in ("before", "after", "mask")
            )
            render_street.render(149, False, before, 63)
            render_street.render(149, False, after, 63, masonry_weathering=True)
            with (
                patch.object(render_street, "shade", brick_mask),
                patch.object(
                    render_street, "sky_color", lambda d: np.zeros((*d.shape, 3))
                ),
            ):
                render_street.render(149, False, mask, 63)
            with (
                Image.open(before) as a,
                Image.open(after) as b,
                Image.open(mask) as surface,
            ):
                changed = np.any(np.asarray(a) != np.asarray(b), axis=2)
                brick = (
                    np.asarray(surface.convert("L").filter(ImageFilter.MaxFilter(9)))
                    > 0
                )
            self.assertGreater(np.count_nonzero(changed), 1000)
            self.assertFalse(np.any(changed & ~brick))
