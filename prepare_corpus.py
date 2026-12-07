"""Prepare balanced street stimuli in a new directory for the blind-test service."""

import argparse
import hashlib
import io
import struct
import tempfile
import zlib
from pathlib import Path

from PIL import Image, ImageCms, ImageOps

from render_street import render

# Match broad camera orientations in the references without pairing trials in the UI.
VIEWS = (
    (56276, 3, 90),
    (56289, 33, 82),
    (56365, 29, 48),
    (56757, 17, -14),
    (56759, 38, 16),
)


def chunk(kind, data):
    return (
        struct.pack(">I", len(data))
        + kind
        + data
        + struct.pack(">I", zlib.crc32(kind + data))
    )


def normalize(source, dest):
    with Image.open(source) as original:
        im = ImageOps.exif_transpose(original)
        if im.info.get("icc_profile"):
            profile = ImageCms.ImageCmsProfile(io.BytesIO(im.info["icc_profile"]))
            im = ImageCms.profileToProfile(
                im, profile, ImageCms.createProfile("sRGB"), outputMode="RGB"
            )
        im = ImageOps.fit(
            im.convert("RGB"), (960, 540), method=Image.Resampling.LANCZOS
        )
    # Fixed unfiltered rows and uncompressed DEFLATE make byte length independent of scene detail.
    pixels = im.tobytes()
    rows = b"".join(b"\x00" + pixels[i : i + 2880] for i in range(0, len(pixels), 2880))
    header = struct.pack(">IIBBBBB", 960, 540, 8, 2, 0, 0, 0)
    dest.write_bytes(
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", header)
        + chunk(b"IDAT", zlib.compress(rows, 0))
        + chunk(b"IEND", b"")
    )


def verify_reference_photos(sources):
    """Require the original bytes documented for the current trial photographs."""
    manifest = sources / "SHA256SUMS"
    entries = [
        line.split() for line in manifest.read_text().splitlines() if line.strip()
    ]
    expected = {path: digest for digest, path in entries}
    names = {f"{photo}.jpg" for photo, _, _ in VIEWS}
    if set(expected) != names or len(entries) != len(names):
        raise ValueError(
            "The reference photo manifest must contain each selected photo exactly once"
        )
    for name in sorted(names):
        actual = hashlib.sha256((sources / name).read_bytes()).hexdigest()
        if actual != expected[name]:
            raise ValueError(f"Reference photo differs from its recorded bytes: {name}")


def prepare(output):
    if output.exists():
        raise FileExistsError(f"Choose a new output directory: {output}")
    output.parent.mkdir(parents=True, exist_ok=True)
    sources = Path(__file__).resolve().parent / "reference" / "philadelphia"
    verify_reference_photos(sources)
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        staging = Path(tmp) / "corpus"
        for label in ("photo", "generated"):
            (staging / label).mkdir(parents=True)
        for photo, seed, heading in VIEWS:
            normalize(sources / f"{photo}.jpg", staging / "photo" / f"{photo}.png")
            source = Path(tmp) / "render.png"
            render(seed, False, source, heading)
            normalize(source, staging / "generated" / f"{seed}.png")
        staging.rename(output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    prepare(parser.parse_args().output)
