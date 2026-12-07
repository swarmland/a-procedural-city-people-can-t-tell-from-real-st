"""Score screened GitHub Pages ballots using the offline study key."""

import argparse
import base64
import json
import re
import subprocess
from datetime import datetime
from pathlib import Path

MARKER = re.compile(r"<!-- street-study-ballot-v1 -->\s*([A-Za-z0-9+/=]+)\s*")


def check_cutoff(item, cutoff):
    number = item["number"]
    if datetime.fromisoformat(item["created_at"]) >= cutoff:
        raise ValueError(f"Issue {number}: ballot was created at or after the cutoff")
    if "last_edited_at" not in item:
        raise ValueError(f"Issue {number}: snapshot is missing ballot edit metadata")
    last_edit = item["last_edited_at"]
    if last_edit is not None and datetime.fromisoformat(last_edit) >= cutoff:
        raise ValueError(f"Issue {number}: ballot was edited at or after the cutoff")


def score(private, issues, accepted, cutoff):
    record = json.loads((private / "answers.json").read_text())
    version, truth = record["version"], record["labels"]
    if len(truth) != 10 or sum(truth) != 5 or not set(truth) <= {0, 1}:
        raise ValueError("Expected a balanced ten-image answer key")
    if not accepted or len(set(accepted)) != len(accepted):
        raise ValueError(
            "Supply distinct issue numbers from genuine screened participants"
        )
    by_number = {item["number"]: item for item in issues}
    users, nonces = set(), set()
    totals = [{"correct": 0, "trials": 0} for _ in range(2)]
    for number in accepted:
        item = by_number[number]
        check_cutoff(item, cutoff)
        author = item.get("user") or {}
        account = author.get("id")
        if author.get("type") != "User" or not account or account in users:
            raise ValueError(
                f"Issue {number}: use one ballot per screened GitHub account"
            )
        body = MARKER.fullmatch(item.get("body") or "")
        if item["title"] != f"Philadelphia street study ballot {version}" or not body:
            raise ValueError(f"Issue {number}: wrong deck or malformed ballot")
        cipher = base64.b64decode(body[1], validate=True)
        if len(cipher) != 256:
            raise ValueError(f"Issue {number}: unexpected ballot size")
        decrypted = subprocess.run(
            [
                "openssl",
                "pkeyutl",
                "-decrypt",
                "-inkey",
                str(private / "ballot-key.pem"),
                "-pkeyopt",
                "rsa_padding_mode:oaep",
                "-pkeyopt",
                "rsa_oaep_md:sha256",
                "-pkeyopt",
                "rsa_mgf1_md:sha256",
            ],
            input=cipher,
            check=False,
            capture_output=True,
        )
        packet = decrypted.stdout
        nonce, guesses = packet[16:24], packet[24:]
        if (
            decrypted.returncode
            or len(packet) != 34
            or packet[:16] != version.encode()
            or not set(guesses) <= {0, 1}
        ):
            raise ValueError(f"Issue {number}: invalid encrypted ballot")
        if nonce in nonces:
            raise ValueError(f"Issue {number}: duplicate ballot")
        users.add(account)
        nonces.add(nonce)
        for label, guess in zip(truth, guesses, strict=True):
            totals[label]["trials"] += 1
            totals[label]["correct"] += int(guess == label)
    correct = sum(counts["correct"] for counts in totals)
    trials = sum(counts["trials"] for counts in totals)
    return {
        "version": version,
        "sessions": len(users),
        "trials": trials,
        "correct": correct,
        "accuracy": correct / trials,
        "by_class": {"generated": totals[0], "photo": totals[1]},
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("private", "issues", "accepted"):
        parser.add_argument(name, type=Path)
    parser.add_argument(
        "--context", required=True, help="Recruitment, cutoff and inclusion criteria"
    )
    parser.add_argument(
        "--cutoff", required=True, help="Announced UTC cutoff, in ISO 8601 format"
    )
    args = parser.parse_args()
    if not args.context.strip():
        parser.error("Record the recruitment context and cutoff")
    pages = json.loads(args.issues.read_text())
    issues = (
        [item for page in pages for item in page]
        if pages and isinstance(pages[0], list)
        else pages
    )
    try:
        cutoff = datetime.fromisoformat(args.cutoff)
        if cutoff.utcoffset() is None:
            raise ValueError("Specify a timezone for the cutoff")
        result = score(
            args.private, issues, json.loads(args.accepted.read_text()), cutoff
        )
    except (KeyError, ValueError) as error:
        parser.exit(1, f"{error}\n")
    print(json.dumps({**result, "collection_context": args.context}, indent=2))
