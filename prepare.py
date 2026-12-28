"""Rebuild the two CC BY extracts using Python's standard library."""

import hashlib
import io
import random
import urllib.request
import zipfile
from pathlib import Path

SOURCES = {
    "raisin": (
        "850/raisin.zip",
        "5d516c040923fd154ecf85e31b6e1b5a096724fa0e68d588c33fb5a2f0c3e5db",
        ("Kecimen", "Besni"),
        [0, 1, 2, 3, 4, 5, 6],
    ),
    "bean": (
        "602/dry+bean+dataset.zip",
        "0a64eff5be87f48c3dbbfc0a12a56c5d5b5167ef8e61cd45d69b3e7c7130c06f",
        ("SEKER", "SIRA"),
        [0, 2, 3, 5, 6, 8, 1],
    ),
}
ROOT = Path(__file__).parent / "data"


def extract(name, raw):
    _, checksum, classes, indices = SOURCES[name]
    if hashlib.sha256(raw).hexdigest() != checksum:
        raise ValueError("Upstream archive changed")
    z = zipfile.ZipFile(io.BytesIO(raw))
    if name == "raisin":
        z = zipfile.ZipFile(io.BytesIO(z.read("Raisin_Dataset.zip")))
    lines = (
        z.read(next(f for f in z.namelist() if f.endswith(".arff")))
        .decode()
        .splitlines()
    )
    groups = {k: [] for k in classes}
    seen = set()
    for line in lines:
        row = line.strip().split(",")
        if row[-1] in groups:
            values = tuple(row[i] for i in indices)
            key = tuple(map(float, values))
            if key not in seen:
                seen.add(key)
                groups[row[-1]].append(",".join((*values, row[-1])))
    rng = random.Random(412)
    table = [
        "Area,Major axis,Minor axis,Eccentricity,Convex area,Extent,Perimeter,Variety"
    ]
    for group in groups.values():
        rng.shuffle(group)
        if len(group) < 450:
            raise ValueError("Insufficient unique rows")
        table.extend(group[:450])
    return ("\n".join(table) + "\n").encode()


if __name__ == "__main__":
    for name, (path, *_) in SOURCES.items():
        with urllib.request.urlopen(
            "https://archive.ics.uci.edu/static/public/" + path, timeout=30
        ) as response:
            (ROOT / f"{name}.csv").write_bytes(extract(name, response.read()))
