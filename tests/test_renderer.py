import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]


class StreetRenderTest(unittest.TestCase):
    def test_render_examples_in_fresh_processes(self):
        with tempfile.TemporaryDirectory() as folder:
            frames = []
            for index, (seed, narrow) in enumerate(
                ((17, False), (29, False), (17, True), (17, False))
            ):
                path = Path(folder) / f"{index}.png"
                cmd = [
                    sys.executable,
                    str(ROOT / "render_street.py"),
                    "--seed",
                    str(seed),
                    "--output",
                    str(path),
                ]
                if narrow:
                    cmd.append("--narrow")
                subprocess.run(cmd, check=True)
                with Image.open(path) as image:
                    self.assertEqual((image.mode, image.size), ("RGB", (960, 540)))
                    self.assertFalse(image.getexif())
                frames.append(path.read_bytes())
            self.assertEqual(frames[0], frames[3])
            self.assertEqual(len(set(frames[:3])), 3)
