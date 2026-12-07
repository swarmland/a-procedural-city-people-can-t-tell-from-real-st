"""Read and export aggregate results for a single frozen street-study corpus."""

import argparse
import json
import sqlite3
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path

CLASSES = ("photo", "generated")


def summarize(db, version, *, enrolled=None):
    args = (version,)
    enrollment_filter = ""
    if enrolled is not None:
        enrollment_filter = """
            AND ? = EXISTS (
                SELECT 1 FROM study_invitations AS i
                WHERE i.session_id = s.id AND i.version = s.version
            )
        """
        args += (enrolled,)
    rows = db.execute(
        """
        SELECT substr(t.asset, 1, instr(t.asset, '/') - 1) AS label,
               COUNT(DISTINCT s.id) AS sessions, COUNT(*) AS trials,
               SUM(t.answer = substr(t.asset, 1, instr(t.asset, '/') - 1)) AS correct
        FROM sessions AS s JOIN trials AS t ON s.id = t.session
        WHERE s.completed = 1 AND s.version = ?
    """
        + enrollment_filter
        + " GROUP BY label",
        args,
    )
    by_class = {label: {"trials": 0, "correct": 0} for label in CLASSES}
    sessions = 0
    for row in rows:
        # Every completed session contains five trials of each class.
        sessions = row["sessions"]
        by_class[row["label"]] = {
            "trials": row["trials"],
            "correct": row["correct"],
        }
    trials = sum(group["trials"] for group in by_class.values())
    correct = sum(group["correct"] for group in by_class.values())
    return {
        "version": version,
        "sessions": sessions,
        "trials": trials,
        "correct": correct,
        "accuracy": correct / trials if trials else None,
        "by_class": by_class,
    }


def export(database, version, context, *, enrolled_only=False):
    uri = database.resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as db:
        db.row_factory = sqlite3.Row
        enrollment_available = (
            db.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='study_invitations'"
            ).fetchone()
            is not None
        )
        if enrolled_only and not enrollment_available:
            raise ValueError("This database has no enrolled cohort")
        result = summarize(
            db, version, enrolled=enrolled_only if enrollment_available else None
        )
    if not result["sessions"]:
        raise ValueError(f"No completed sessions for corpus {version}")
    if not context.strip():
        raise ValueError("Describe recruitment and collection dates in --context")
    return {
        **result,
        "collection_context": context.strip(),
        "exported_at": datetime.now(UTC).isoformat(timespec="seconds"),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", required=True, type=Path)
    parser.add_argument(
        "--version", required=True, help="Corpus version from the study"
    )
    parser.add_argument(
        "--context", required=True, help="Recruitment method and collection dates"
    )
    parser.add_argument(
        "--enrolled-only",
        action="store_true",
        help="Export only completed invited sessions",
    )
    args = parser.parse_args()
    try:
        report = export(
            args.database, args.version, args.context, enrolled_only=args.enrolled_only
        )
    except (ValueError, sqlite3.Error) as error:
        parser.exit(1, f"{error}\n")
    print(json.dumps(report, indent=2))
