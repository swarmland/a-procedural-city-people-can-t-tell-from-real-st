"""Anonymous, balanced street-image trials backed by SQLite."""

import argparse
import hashlib
import secrets
import sqlite3
import struct
import zlib
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from flask import Flask, abort, g, jsonify, render_template, request, send_file

from study_enrollment import INVITATION_SCHEMA, invitation_digest
from study_results import CLASSES, summarize

TRIALS = 10


def validate_stimulus(path):
    data = path.read_bytes()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError(f"Expected PNG signature: {path}")
    offset = 8
    for expected in (b"IHDR", b"IDAT", b"IEND"):
        if len(data) - offset < 12:
            raise ValueError(f"Truncated {expected.decode()} chunk: {path}")
        size, kind = struct.unpack_from(">I4s", data, offset)
        end = offset + 8 + size
        if kind != expected or end + 4 > len(data):
            raise ValueError(f"Expected exactly IHDR, IDAT and IEND chunks: {path}")
        payload = data[offset + 8 : end]
        checksum = struct.unpack_from(">I", data, end)[0]
        if checksum != zlib.crc32(data[offset + 4 : end]):
            raise ValueError(f"Invalid {kind.decode()} checksum: {path}")
        if kind == b"IHDR" and payload != struct.pack(
            ">IIBBBBB", 960, 540, 8, 2, 0, 0, 0
        ):
            raise ValueError(f"Expected normalized 960 × 540 RGB PNG: {path}")
        if kind == b"IEND" and (size or end + 4 != len(data)):
            raise ValueError(f"Unexpected bytes at end of PNG: {path}")
        offset = end + 4


def load_corpus(directory):
    corpus = {}
    for label in CLASSES:
        files = sorted((directory / label).glob("*.png"))
        if len(files) < TRIALS // 2:
            raise ValueError(f"Need at least five PNGs in {directory / label}")
        for path in files:
            validate_stimulus(path)
            corpus[f"{label}/{path.name}"] = path
    if len({p.stat().st_size for p in corpus.values()}) != 1:
        raise ValueError("Normalize all trial PNGs to the same byte length first")
    return corpus


def create_app(directory, database, *, secure_cookie=False, invite_only=False):
    app = Flask(__name__)
    corpus = load_corpus(Path(directory))
    with closing(sqlite3.connect(database)) as db:
        db.executescript("""
            CREATE TABLE IF NOT EXISTS sessions (
                id TEXT PRIMARY KEY, version TEXT NOT NULL, completed INTEGER NOT NULL DEFAULT 0
            );
            CREATE TABLE IF NOT EXISTS trials (
                session TEXT NOT NULL REFERENCES sessions(id), ordinal INTEGER NOT NULL,
                token TEXT NOT NULL UNIQUE, asset TEXT NOT NULL, answer TEXT,
                PRIMARY KEY (session, ordinal)
            );
        """)
        db.execute(INVITATION_SCHEMA)

    digest = hashlib.sha256()
    for key, path in sorted(corpus.items()):
        digest.update(
            key.encode() + b"\x00" + hashlib.sha256(path.read_bytes()).digest()
        )
    version = digest.hexdigest()[:16]

    def connection():
        if "db" not in g:
            g.db = sqlite3.connect(database, timeout=8)
            g.db.row_factory = sqlite3.Row
        return g.db

    @app.teardown_appcontext
    def close_db(_error):
        if "db" in g:
            g.db.close()

    @app.after_request
    def headers(response):
        response.headers.update(
            {
                "Cache-Control": "no-store, no-transform",
                "X-Content-Type-Options": "nosniff",
                "Referrer-Policy": "no-referrer",
                "Content-Security-Policy": "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'",
            }
        )
        return response

    def current():
        sid = request.cookies.get("street_trial", "")
        return (
            connection()
            .execute(
                """
                SELECT * FROM sessions AS s WHERE s.id = ? AND s.version = ?
                AND ? = EXISTS (
                    SELECT 1 FROM study_invitations AS i
                    WHERE i.session_id = s.id AND i.version = s.version
                )
                """,
                (sid, version, invite_only),
            )
            .fetchone()
        )

    def pending(sid):
        return (
            connection()
            .execute(
                "SELECT * FROM trials WHERE session=? AND answer IS NULL ORDER BY ordinal LIMIT 1",
                (sid,),
            )
            .fetchone()
        )

    def state(session):
        if session is None:
            return {"stage": "start"}
        trial = pending(session["id"])
        if trial:
            return {
                "stage": "trial",
                "number": trial["ordinal"] + 1,
                "total": TRIALS,
                "image": "/image/" + trial["token"],
                "token": trial["token"],
            }
        correct = (
            connection()
            .execute(
                "SELECT COUNT(*) FROM trials WHERE session=? AND answer=substr(asset,1,instr(asset,'/')-1)",
                (session["id"],),
            )
            .fetchone()[0]
        )
        return {"stage": "done", "correct": correct, "total": TRIALS}

    @app.get("/")
    def index():
        return render_template(
            "index.html",
            rehearsal=app.config.get("QA_REHEARSAL", False),
            invite_only=invite_only,
        )

    @app.get("/state")
    def get_state():
        return jsonify(state(current()))

    @app.post("/start")
    def start():
        payload = request.get_json(silent=True)
        if invite_only:
            if not isinstance(payload, dict) or payload.get("participate") is not True:
                abort(400)
        elif payload != {"participate": True}:
            abort(400)
        session = current()
        if session:
            return jsonify(state(session))
        if invite_only:
            code = payload.get("invitation")
            if not isinstance(code, str) or len(code) != 32:
                abort(403)
        sid = secrets.token_urlsafe(32)
        rng = secrets.SystemRandom()
        deck = []
        for label in CLASSES:
            deck.extend(
                rng.sample(
                    [key for key in corpus if key.startswith(label + "/")], TRIALS // 2
                )
            )
        rng.shuffle(deck)
        db = connection()
        with db:
            db.execute("INSERT INTO sessions(id,version) VALUES (?,?)", (sid, version))
            if invite_only:
                claimed = db.execute(
                    """
                    UPDATE study_invitations SET session_id = ?
                    WHERE digest = ? AND version = ? AND session_id IS NULL
                    """,
                    (sid, invitation_digest(code), version),
                )
                if claimed.rowcount != 1:
                    abort(403)
            db.executemany(
                "INSERT INTO trials(session,ordinal,token,asset) VALUES (?,?,?,?)",
                [
                    (sid, index, secrets.token_urlsafe(24), key)
                    for index, key in enumerate(deck)
                ],
            )
        response = jsonify(state({"id": sid}))
        response.set_cookie(
            "street_trial",
            sid,
            httponly=True,
            secure=secure_cookie,
            samesite="Strict",
            max_age=2592000,
        )
        return response

    @app.get("/image/<token>")
    def image(token):
        session = current()
        trial = pending(session["id"]) if session else None
        if trial is None or trial["token"] != token:
            abort(404)
        response = send_file(
            corpus[trial["asset"]],
            mimetype="image/png",
            download_name="street.png",
            conditional=False,
            etag=False,
        )
        response.headers.pop("Last-Modified", None)
        return response

    @app.post("/answer")
    def answer():
        payload = request.get_json(silent=True)
        if (
            not isinstance(payload, dict)
            or payload.get("choice") not in CLASSES
            or not isinstance(payload.get("token"), str)
        ):
            abort(400)
        session = current()
        if not session:
            abort(404)
        db = connection()
        sid = session["id"]
        with db:
            db.execute("BEGIN IMMEDIATE")
            trial = db.execute(
                "SELECT * FROM trials WHERE session=? AND token=?",
                (sid, payload["token"]),
            ).fetchone()
            if not trial:
                abort(404)
            if trial["answer"] is not None:
                if trial["answer"] != payload["choice"]:
                    abort(409)
            else:
                if pending(sid)["token"] != trial["token"]:
                    abort(409)
                db.execute(
                    "UPDATE trials SET answer=? WHERE token=?",
                    (payload["choice"], trial["token"]),
                )
                if trial["ordinal"] == TRIALS - 1:
                    db.execute("UPDATE sessions SET completed=1 WHERE id=?", (sid,))
        return jsonify(state(session))

    @app.get("/results")
    def results():
        return jsonify(summarize(connection(), version, enrolled=invite_only))

    return app


if __name__ == "__main__":
    from waitress import serve

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--corpus", required=True, type=Path)
    storage = parser.add_mutually_exclusive_group(required=True)
    storage.add_argument(
        "--database", type=Path, help="Persistent human study database"
    )
    storage.add_argument(
        "--qa",
        action="store_true",
        help="Rehearse with an automatically discarded database",
    )
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument(
        "--secure-cookie",
        action="store_true",
        help="Use behind a public HTTPS endpoint",
    )
    parser.add_argument(
        "--invite-only",
        action="store_true",
        help="Enroll only holders of an unused invitation",
    )
    args = parser.parse_args()
    if args.qa:
        if args.host != "127.0.0.1" or args.invite_only:
            parser.error("--qa requires loopback and anonymous enrollment")
        with TemporaryDirectory(prefix="street-qa-") as folder:
            app = create_app(args.corpus, Path(folder) / "practice.sqlite")
            app.config["QA_REHEARSAL"] = True
            serve(app, host=args.host, port=args.port)
    else:
        serve(
            create_app(
                args.corpus,
                args.database,
                secure_cookie=args.secure_cookie,
                invite_only=args.invite_only,
            ),
            host=args.host,
            port=args.port,
        )
