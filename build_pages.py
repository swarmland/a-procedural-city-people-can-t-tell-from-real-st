"""Freeze a Pages deck and write scoring material to a separate private directory."""

import argparse
import hashlib
import io
import json
import random
import secrets
import shutil
import subprocess
from pathlib import Path

from PIL import Image

from prepare_corpus import normalize


def build(corpus, public, private):
    if public == private or public in private.parents or private in public.parents:
        raise ValueError("Use disjoint public and private directories")
    by_class = [
        sorted((corpus / label).glob("*.png")) for label in ("generated", "photo")
    ]
    if [len(paths) for paths in by_class] != [5, 5]:
        raise ValueError("Expected exactly five source images in each class")
    private.mkdir(mode=0o700)
    public.mkdir()
    (public / "images").mkdir()
    key = private / "ballot-key.pem"
    subprocess.run(
        [
            "openssl",
            "genpkey",
            "-algorithm",
            "RSA",
            "-pkeyopt",
            "rsa_keygen_bits:2048",
            "-out",
            str(key),
        ],
        check=True,
        stderr=subprocess.DEVNULL,
    )
    key.chmod(0o600)
    public_key = subprocess.check_output(
        ["openssl", "pkey", "-in", str(key), "-pubout"], text=True
    )
    rng = random.SystemRandom()
    items = [(label, path) for label, paths in enumerate(by_class) for path in paths]
    rng.shuffle(items)
    files, labels = [], []
    fingerprint = hashlib.sha256(public_key.encode())
    for label, path in items:
        # Apply the same small private crop distribution to both classes.
        with Image.open(path) as source:
            margins = [rng.randint(2, 12) for _ in range(4)]
            crop = source.crop(
                (
                    margins[0],
                    margins[1],
                    source.width - margins[2],
                    source.height - margins[3],
                )
            )
            buffer = io.BytesIO()
            crop.save(buffer, format="PNG")
            buffer.seek(0)
        name = "images/" + secrets.token_hex(12) + ".png"
        normalize(buffer, public / name)
        fingerprint.update((public / name).read_bytes())
        files.append(name)
        labels.append(label)
    version = fingerprint.hexdigest()[:16]
    manifest = {"version": version, "images": files, "publicKey": public_key}
    (public / "deck.json").write_text(json.dumps(manifest))
    answers = private / "answers.json"
    answers.write_text(json.dumps({"version": version, "labels": labels}))
    answers.chmod(0o600)
    for path in (Path(__file__).parent / "pages").iterdir():
        shutil.copyfile(path, public / path.name)
    (public / ".nojekyll").touch()
    print(version)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("corpus", "public", "private"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    build(args.corpus.resolve(), args.public.resolve(), args.private.resolve())
