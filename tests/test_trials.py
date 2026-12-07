import sqlite3
import struct
import tempfile
import unittest
import zlib
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from threading import Barrier

from app import create_app, load_corpus
from study_enrollment import issue
from study_results import export


def fixture(value, compression=0):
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
        + chunk(b"IDAT", zlib.compress(rows, compression))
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
        with closing(sqlite3.connect(self.db)) as db:
            self.assertEqual(
                db.execute("SELECT count(DISTINCT asset) FROM trials").fetchone()[0], 10
            )

    def test_invalid_stimuli_are_rejected_before_serving(self):
        target = self.root / "photo" / "0.png"
        original = target.read_bytes()
        variants = (
            (original[:16], "Truncated IHDR"),
            (
                original[:29] + b"\x00\x00\x00\x00" + original[33:],
                "Invalid IHDR checksum",
            ),
            (original[:-12] + original[33:45] + original[-12:], "Expected exactly"),
            (original + b"origin=photo", "Unexpected bytes at end"),
        )
        for data, message in variants:
            with self.subTest(message=message):
                target.write_bytes(data)
                with self.assertRaisesRegex(ValueError, message):
                    load_corpus(self.root)
        target.write_bytes(fixture(0, compression=6))
        with self.assertRaisesRegex(ValueError, "same byte length"):
            load_corpus(self.root)
        target.write_bytes(original)
        (self.root / "generated" / "0.png").unlink()
        with self.assertRaisesRegex(ValueError, "Need at least five"):
            load_corpus(self.root)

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

    def test_invited_cohort_excludes_anonymous_and_other_versions(self):
        def finish(client, state):
            for _ in range(10):
                state = client.post(
                    "/answer", json={"token": state["token"], "choice": "photo"}
                ).json
            self.assertEqual(state["stage"], "done")

        anonymous = self.client.post("/start", json={"participate": True})
        finish(self.client, anonymous.json)
        invited = create_app(self.root, self.db, invite_only=True)
        version = invited.test_client().get("/results").json["version"]
        code, second_code = issue(self.db, version, 2)

        other_cohort = invited.test_client()
        other_cohort.set_cookie(
            "street_trial", self.client.get_cookie("street_trial").value
        )
        self.assertEqual(other_cohort.get("/state").json, {"stage": "start"})
        self.assertEqual(
            other_cohort.post("/start", json={"participate": True}).status_code, 403
        )
        gate = Barrier(2)

        def compete():
            client = invited.test_client()
            gate.wait(timeout=3)
            response = client.post(
                "/start", json={"participate": True, "invitation": code}
            )
            return client, response

        with ThreadPoolExecutor(max_workers=2) as pool:
            attempts = [pool.submit(compete) for _ in range(2)]
            (winner, accepted), (loser, rejected) = sorted(
                (task.result() for task in attempts),
                key=lambda pair: pair[1].status_code,
            )
        self.assertEqual((accepted.status_code, rejected.status_code), (200, 403))
        self.assertIsNone(loser.get_cookie("street_trial"))
        self.assertEqual(winner.get("/results").json["sessions"], 0)
        with self.assertRaisesRegex(ValueError, "No completed sessions"):
            export(self.db, version, "QA", enrolled_only=True)

        resumed = create_app(self.root, self.db, invite_only=True).test_client()
        resumed.set_cookie("street_trial", winner.get_cookie("street_trial").value)
        self.assertEqual(resumed.get("/state").json, accepted.json)
        finish(resumed, accepted.json)

        (self.root / "photo" / "0.png").write_bytes(fixture(42))
        newer = create_app(self.root, self.db, invite_only=True).test_client()
        newer_version = newer.get("/results").json["version"]
        self.assertNotEqual(version, newer_version)
        self.assertEqual(
            newer.post(
                "/start", json={"participate": True, "invitation": second_code}
            ).status_code,
            403,
        )
        (newer_code,) = issue(self.db, newer_version, 1)
        finish(
            newer,
            newer.post(
                "/start", json={"participate": True, "invitation": newer_code}
            ).json,
        )
        self.assertEqual(newer.get("/results").json["sessions"], 1)
        report = export(self.db, version, "QA", enrolled_only=True)
        self.assertEqual(
            (report["sessions"], report["trials"], report["correct"]), (1, 10, 5)
        )
        self.assertNotIn(code, str(report))
        anonymous_result = self.client.get("/results").json
        self.assertEqual(anonymous_result["sessions"], 1)
        anonymous_archive = export(self.db, version, "Anonymous QA")
        self.assertEqual(anonymous_archive["sessions"], anonymous_result["sessions"])

    def test_failed_deck_creation_does_not_consume_invitation(self):
        invited = create_app(self.root, self.db, invite_only=True)
        invited.testing = True
        client = invited.test_client()
        version = client.get("/results").json["version"]
        (code,) = issue(self.db, version, 1)
        with closing(sqlite3.connect(self.db)) as db, db:
            db.execute("""
                CREATE TRIGGER reject_deck BEFORE INSERT ON trials
                BEGIN SELECT RAISE(ABORT, 'simulated failure'); END
            """)
        payload = {"participate": True, "invitation": code}
        with self.assertRaisesRegex(sqlite3.IntegrityError, "simulated failure"):
            client.post("/start", json=payload)
        with closing(sqlite3.connect(self.db)) as db, db:
            self.assertEqual(
                db.execute("SELECT COUNT(*) FROM sessions").fetchone(), (0,)
            )
            self.assertEqual(
                db.execute("SELECT session_id FROM study_invitations").fetchone(),
                (None,),
            )
            db.execute("DROP TRIGGER reject_deck")
        self.assertEqual(client.post("/start", json=payload).status_code, 200)
