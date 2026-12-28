"""Run from the repository root. --check recomputes every cell and stream."""

import argparse
import json
import math
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from detector import METHODS, compare, np, slices
from samples import CASES, DATA, dataset, sample

OUT = Path(__file__).parent / "evaluation.json"
SEED = 194231
REPS = 599
TRIALS = 300
STREAMS = 400
LOOKS = 10
SIZES = [32, 64, 128]


def wilson(hits, n):
    z = 1.95996398454
    p = hits / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    r = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return {
        "hits": int(hits),
        "total": n,
        "rate": round(p, 6),
        "lo": round(max(0, c - r), 6),
        "hi": round(min(1, c + r), 6),
    }


def cell(task):
    name, case, n = task
    features, _, cut, _, _ = dataset(name)
    extent = features[1:].index("Extent")
    results = []
    eligible = localized = 0
    for i in range(TRIALS):
        rng = np.random.default_rng(
            [SEED, list(DATA).index(name), list(CASES).index(case), n, i]
        )
        a, b = sample(name, case, n, rng)
        _, p, adj, _ = compare(a, b, REPS, rng)
        results.append([*p, min(adj)])
        if case in ("local", "null"):
            lower, _upper = slices(a, b, cut, REPS, rng)
            if "adjusted" in lower:
                eligible += 1
                localized += int(lower["adjusted"][extent] <= 0.05)
    counts = (np.array(results) <= 0.05).sum(axis=0)
    return dict(
        dataset=name,
        case=case,
        n=n,
        tests=[wilson(int(c), TRIALS) for c in counts],
        **(
            {"lower_extent": wilson(localized, TRIALS), "eligible": eligible}
            if case in ("local", "null")
            else {}
        ),
    )


def stream(task):
    name, i = task
    rng = np.random.default_rng([SEED, 99, list(DATA).index(name), i])
    x = rng.permutation(dataset(name)[1].reshape(-1, 7))
    p = []
    for _ in range(LOOKS):
        incoming = rng.choice(x[32:], 32, replace=False)
        p.append(min(compare(x[:32], incoming, REPS, rng)[2]))
    return np.minimum.accumulate(p)


def evaluate(workers):
    cells = [(name, case, n) for name in DATA for case in CASES for n in SIZES]
    with ProcessPoolExecutor(workers) as exe:
        power = list(exe.map(cell, cells))
        seq = {}
        for name in DATA:
            minima = np.array(
                list(exe.map(stream, [(name, i) for i in range(STREAMS)], chunksize=10))
            )
            seq[name] = {
                key: [wilson(int(k), STREAMS) for k in (minima <= limit).sum(axis=0)]
                for key, limit in [("repeated", 0.05), ("budgeted", 0.05 / LOOKS)]
            }
    checks = {
        "null": max(
            max(s["rate"] for s in row["tests"])
            for row in power
            if row["case"] == "null"
        )
        <= 0.10,
        "strong": min(
            row["tests"][-1]["rate"]
            for row in power
            if row["case"] == "strong" and row["n"] == 128
        )
        >= 0.80,
        "budget": max(s["budgeted"][-1]["rate"] for s in seq.values()) <= 0.1,
    }
    return {
        "seed": SEED,
        "reps": REPS,
        "numpy": np.__version__,
        "data": {name: dataset(name)[4] for name in DATA},
        "methods": METHODS + ["Holm alarm"],
        "sizes": SIZES,
        "power": power,
        "sequential": seq,
        "checks": checks,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--workers", type=int, default=3)
    args = parser.parse_args()
    result = evaluate(args.workers)
    encoded = (json.dumps(result, indent=2, ensure_ascii=False) + "\n").encode()
    if args.check:
        if OUT.read_bytes() != encoded:
            raise SystemExit("Replay differs")
        print("Byte-identical evaluation")
    else:
        OUT.write_bytes(encoded)
    print(result["checks"])
    if not all(result["checks"].values()):
        raise SystemExit("Release checks failed")
