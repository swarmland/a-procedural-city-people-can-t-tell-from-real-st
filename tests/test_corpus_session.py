import hashlib
import io
import shutil
import struct
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from app import create_app
from prepare_corpus import prepare, verify_reference_photos


class CorpusSessionTest(unittest.TestCase):
    def test_reference_manifest_rejects_a_substituted_jpeg(self):
        sources = Path(__file__).resolve().parents[1] / "reference" / "philadelphia"
        with tempfile.TemporaryDirectory() as directory:
            copies = Path(directory) / "reference"
            shutil.copytree(sources, copies)
            verify_reference_photos(copies)
            shutil.copyfile(copies / "56289.jpg", copies / "56276.jpg")
            with self.assertRaisesRegex(ValueError, r"differs.*56276[.]jpg"):
                verify_reference_photos(copies)

    def test_full_deck_from_reference_photographs_and_seeds(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            corpus = root / "corpus"
            prepare(corpus)
            app = create_app(corpus, root / "qa.sqlite")
            with app.test_client() as client:
                state = client.post("/start", json={"participate": True}).json
                hashes = set()
                lengths = set()
                headers = set()
                for number in range(1, 11):
                    self.assertEqual(state["number"], number)
                    with client.get(state["image"]) as response:
                        self.assertEqual(response.status_code, 200)
                        response.direct_passthrough = False
                        data = response.data
                        lengths.add(len(data))
                        headers.add(tuple(sorted(response.headers)))
                    hashes.add(hashlib.sha256(data).digest())
                    with Image.open(io.BytesIO(data)) as image:
                        image.load()
                        self.assertEqual(
                            (image.format, image.mode, image.size),
                            ("PNG", "RGB", (960, 540)),
                        )
                        self.assertFalse(image.info)
                    offset = 8
                    chunks = []
                    while offset < len(data):
                        size = struct.unpack_from(">I", data, offset)[0]
                        chunks.append(data[offset + 4 : offset + 8])
                        offset += 12 + size
                    self.assertEqual(offset, len(data))
                    self.assertEqual(chunks, [b"IHDR", b"IDAT", b"IEND"])
                    state = client.post(
                        "/answer", json={"token": state["token"], "choice": "photo"}
                    ).json
                self.assertEqual(len(hashes), 10)
                self.assertEqual(len(lengths), 1)
                self.assertEqual(len(headers), 1)
                self.assertEqual(state, {"stage": "done", "correct": 5, "total": 10})
                result = client.get("/results").json
                self.assertEqual(
                    (result["sessions"], result["trials"], result["accuracy"]),
                    (1, 10, 0.5),
                )
