import sqlite3
import struct
import tempfile
import unittest
import zlib
from pathlib import Path

from app import create_app
from study_results import export


def fixture(value):
    def chunk(kind, payload):
        return (
            struct.pack(">I", len(payload))
            + kind
            + payload
            + struct.pack(">I", zlib.crc32(kind + payload))
        )

    header = struct.pack(">IIBBBBB", 960, 540, 8, 2, 0, 0, 0)
    rows = (b"\x00" + bytes([value]) * 2880) * 540
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", header)
        + chunk(b"IDAT", zlib.compress(rows, 0))
        + chunk(b"IEND", b"")
    )


class TrialServiceTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        for i, label in enumerate(("photo", "generated")):
            directory = self.root / label
            directory.mkdir()
            for n in range(5):
                (directory / f"{n}.png").write_bytes(fixture(i * 5 + n))
        self.db = self.root / "qa.sqlite"
        self.app = create_app(self.root, self.db)
        self.client = self.app.test_client()

    def test_balanced_session_scoring_and_restart(self):
        client = self.client
        self.assertIsNone(client.get("/results").json["accuracy"])
        response = client.post("/start", json={"participate": True})
        deck = response.json
        first = deck["token"]
        self.assertEqual(client.post("/start", json={"participate": True}).json, deck)
        empty = {label: {"trials": 0, "correct": 0} for label in ("photo", "generated")}
        self.assertEqual(client.get("/results").json["by_class"], empty)
        expected_headers = None
        for i in range(10):
            self.assertEqual(set(deck), {"stage", "number", "total", "token", "image"})
            self.assertEqual(deck["number"], i + 1)
            img = client.get(deck["image"])
            self.assertEqual(img.status_code, 200)
            with img:
                headers = dict(img.headers)
            self.assertNotIn("Last-Modified", headers)
            self.assertNotIn("ETag", headers)
            self.assertEqual(headers["Content-Type"], "image/png")
            if expected_headers is None:
                expected_headers = headers
            self.assertEqual(headers, expected_headers)
            self.assertEqual(self.app.test_client().get(deck["image"]).status_code, 404)
            payload = {"token": deck["token"], "choice": "photo"}
            deck = client.post("/answer", json=payload).json
            self.assertEqual(client.post("/answer", json=payload).json, deck)
            self.assertEqual(
                client.post(
                    "/answer", json={**payload, "choice": "generated"}
                ).status_code,
                409,
            )
            self.assertEqual(client.get("/results").json["sessions"], int(i == 9))
            if i < 9:
                self.assertEqual(client.get("/results").json["by_class"], empty)
        self.assertEqual(
            client.get("/results").json["by_class"],
            {
                "photo": {"correct": 5, "trials": 5},
                "generated": {"correct": 0, "trials": 5},
            },
        )
        self.assertEqual(deck, {"stage": "done", "correct": 5, "total": 10})
        self.assertEqual(client.get("/image/" + first).status_code, 404)
        restarted = create_app(self.root, self.db).test_client()
        self.assertEqual(restarted.get("/results").json["accuracy"], 0.5)
        clean = create_app(self.root, self.root / "public.sqlite").test_client()
        self.assertEqual(clean.get("/results").json["sessions"], 0)
        with sqlite3.connect(self.db) as db:
            self.assertEqual(
                db.execute("SELECT count(DISTINCT asset) FROM trials").fetchone()[0], 10
            )

    def test_version_export_after_corpus_change(self):
        def finish(client, choice):
            state = client.post("/start", json={"participate": True}).json
            for _ in range(10):
                state = client.post(
                    "/answer", json={"token": state["token"], "choice": choice}
                ).json
            return client.get("/results").json

        first = finish(self.client, "photo")
        (self.root / "photo" / "0.png").write_bytes(fixture(42))
        second_client = create_app(self.root, self.db).test_client()
        second_version = second_client.get("/results").json["version"]
        self.assertNotEqual(first["version"], second_version)
        second_client.post("/start", json={"participate": True})
        with self.assertRaisesRegex(ValueError, "No completed sessions"):
            export(self.db, second_version, "QA")
        second = finish(second_client, "generated")
        for result in (first, second):
            report = export(self.db, result["version"], "QA protocol rehearsal")
            self.assertEqual(report.pop("collection_context"), "QA protocol rehearsal")
            self.assertTrue(report.pop("exported_at"))
            self.assertEqual(report, result)
