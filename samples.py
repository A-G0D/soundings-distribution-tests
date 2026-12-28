import csv
import hashlib
from functools import lru_cache
from pathlib import Path

from detector import np

ROOT = Path(__file__).parent
CASES = {
    "null": "Random split",
    "weak": "Small offset",
    "strong": "Large offset",
    "local": "Lower-area offset",
    "shuffle": "Broken dependence",
    "real": "Variety split",
}
DATA = {"raisin": ["Raisin", "Kecimen", "Besni"], "bean": ["Dry Bean", "SEKER", "SIRA"]}


@lru_cache
def dataset(name):
    path = ROOT / "data" / (name + ".csv")
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    if (
        digest + "  data/" + path.name
        not in (ROOT / "data/checksums.txt").read_text().splitlines()
    ):
        raise ValueError("Dataset checksum mismatch")
    with path.open() as f:
        rows = csv.reader(f)
        header = next(rows)[:-1]
        x = np.array([row[:-1] for row in rows], float).reshape(2, 450, 7)
    dev = x[:, :100].reshape(-1, 7)
    return (
        header,
        x[:, 100:].copy(),
        float(np.median(dev[:, 0])),
        float(dev[:, 5].std()),
        digest,
    )


def sample(name, case, n, rng):
    _, pool, cut, sd, _ = dataset(name)
    if case == "real":
        return tuple(rng.choice(group, n, replace=False) for group in pool)
    a, b = np.split(rng.choice(pool.reshape(-1, 7), 2 * n, replace=False), 2)
    if case == "shuffle":
        rng.shuffle(b[:, 6])
    elif case == "local":
        b[b[:, 0] <= cut, 5] += sd
    elif case in ("weak", "strong"):
        b[:, 5] += sd * (0.35 if case == "weak" else 0.8)
    elif case != "null":
        raise ValueError("Unknown comparison")
    return a, b
