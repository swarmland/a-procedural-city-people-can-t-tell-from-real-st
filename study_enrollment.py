"""Issue one-use invitations for a frozen human study corpus."""

import argparse
import hashlib
import re
import secrets
import sqlite3
from contextlib import closing
from pathlib import Path

INVITATION_SCHEMA = """
CREATE TABLE IF NOT EXISTS study_invitations (
    digest TEXT PRIMARY KEY,
    version TEXT NOT NULL,
    session_id TEXT UNIQUE REFERENCES sessions(id)
)
"""


def invitation_digest(code):
    return hashlib.sha256(code.encode()).hexdigest()


def issue(database, version, count):
    if not re.fullmatch(r"[0-9a-f]{16}", version):
        raise ValueError("Use the 16-character corpus version shown by /results")
    if not 1 <= count <= 100:
        raise ValueError("Issue between 1 and 100 invitations at a time")
    codes = [secrets.token_urlsafe(24) for _ in range(count)]
    uri = database.resolve().as_uri() + "?mode=rw"
    with closing(sqlite3.connect(uri, uri=True)) as db, db:
        db.executemany(
            "INSERT INTO study_invitations(digest, version) VALUES (?, ?)",
            [(invitation_digest(code), version) for code in codes],
        )
    return codes


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", required=True, type=Path)
    parser.add_argument("--version", required=True)
    parser.add_argument("--count", required=True, type=int)
    args = parser.parse_args()
    try:
        for code in issue(args.database, args.version, args.count):
            print(code)
    except (ValueError, sqlite3.Error) as error:
        parser.exit(1, f"{error}\n")
