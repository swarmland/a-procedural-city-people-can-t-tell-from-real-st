import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
from PIL import Image, ImageFilter

import render_street


class GlazingTest(unittest.TestCase):
    def test_glazing_changes_only_visible_panes_at_two_headings(self):
        def material_mask(mat, points, axis, _sign, _half):
            value = 255 if mat.name == "Window glass" and axis == 0 else 0
            return np.full((len(points), 3), value, dtype=np.uint8)

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for seed, heading in ((17, None), (33, 82)):
                with self.subTest(seed=seed):
                    render_street.render(seed, False, root / "before.png", heading)
                    render_street.render(
                        seed, False, root / "after.png", heading, glazing=True
                    )
                    # A black sky isolates glass geometry. Dilation includes the final resampling footprint.
                    with (
                        patch.object(render_street, "shade", material_mask),
                        patch.object(
                            render_street,
                            "sky_color",
                            lambda d: np.zeros((*d.shape, 3)),
                        ),
                    ):
                        render_street.render(seed, False, root / "mask.png", heading)
                    with (
                        Image.open(root / "before.png") as before,
                        Image.open(root / "after.png") as after,
                        Image.open(root / "mask.png") as mask,
                    ):
                        changed = np.any(
                            np.asarray(before) != np.asarray(after), axis=2
                        )
                        panes = (
                            np.asarray(
                                mask.convert("L").filter(ImageFilter.MaxFilter(9))
                            )
                            > 0
                        )
                        self.assertGreater(np.count_nonzero(changed), 1000)
                        self.assertFalse(np.any(changed & ~panes))
