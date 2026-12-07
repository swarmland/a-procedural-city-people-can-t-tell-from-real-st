import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

from render_street import Block, Material, RoofShadows, render


class RoofShadowTest(unittest.TestCase):
    def test_taller_roof_casts_farther_across_ground(self):
        brick = Material("Brick test", (0.3, 0.2, 0.1), brick=True)
        points = np.array(((-4, 0, 0), (-7, 0, 0), (7, 0, 0), (-4, 30, 0)))
        for height, expected in (
            (6.2, (True, False, False, False)),
            (9.05, (True, True, False, False)),
        ):
            block = Block()
            block.box(brick, 4, 0, 0, 4, 22, height)
            np.testing.assert_array_equal(RoofShadows(block).mask(points), expected)

    def test_rebuilds_same_shadow_and_leaves_upper_scene_intact(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            default, shadow, repeat = [
                root / f"{name}.png" for name in ("default", "shadow", "repeat")
            ]
            render(93, True, default, 28)
            render(93, True, shadow, 28, roof_shadows=True)
            render(93, True, repeat, 28, roof_shadows=True)
            self.assertEqual(shadow.read_bytes(), repeat.read_bytes())
            with Image.open(default) as left, Image.open(shadow) as right:
                changed = np.any(np.asarray(left) != np.asarray(right), axis=2)
            self.assertGreater(changed.sum(), 8000)
            self.assertFalse(changed[:250].any())
