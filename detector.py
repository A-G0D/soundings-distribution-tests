"""Permutation inference for two small numeric samples."""

import os

for variable in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS"):
    os.environ[variable] = "1"
import numpy as np

METHODS = ["Max KS", "Gaussian MMD²", "Kernel AUC"]


def labels(n, m, b, rng):
    base = np.arange(n + m) < n
    out = np.empty((b + 1, n + m), dtype=bool)
    out[0] = base
    rng.permuted(np.broadcast_to(base, out[1:].shape), axis=1, out=out[1:])
    return out


def ks(x, groups, n):
    """Vectorized KS at the end of each tied block, in integer units."""
    total = len(x)
    maximum = np.zeros(len(groups), dtype=np.int32)
    observed = []
    for column in x.T:
        order = np.argsort(column)
        end = np.flatnonzero(np.r_[np.diff(column[order]) != 0, True])
        walk = np.cumsum(groups[:, order], axis=1, dtype=np.int32)
        gap = np.abs(walk[:, end] * total - (end.astype(np.int32) + 1) * n)
        d = gap.max(axis=1)
        maximum = np.maximum(maximum, d)
        observed.append(d[0])
    scale = n * (total - n)
    return maximum / scale, np.array(observed) / scale


def standardized(x, train):
    sd = train.std(0)
    return (x - train.mean(0)) / np.where(sd > 1e-12, sd, 1.0)


def kernel(x, y):
    d = (x * x).sum(1)[:, None] + (y * y).sum(1) - 2 * (x @ y.T)
    return np.exp(-np.maximum(d, 0) / (2 * x.shape[1]))


def rank_scores(scores):
    order = np.argsort(scores)
    _, idx, count = np.unique(scores[order], return_index=True, return_counts=True)
    result = np.empty_like(scores, dtype=float)
    result[order] = np.repeat(idx + (count + 1) / 2, count)
    return result


def classifier(a, b, reps, rng):
    # Shuffle within each side before a fixed half split. Labels are +1 for reference.
    a, b = rng.permutation(a), rng.permutation(b)
    i, j = len(a) // 2, len(b) // 2
    x = np.vstack((a[:i], b[:j]))
    y = np.r_[np.full(i, 1 / i), np.full(j, -1 / j)]
    test = standardized(np.vstack((a[i:], b[j:])), x)
    x = standardized(x, x)
    weights = np.linalg.solve(kernel(x, x) + 0.1 * np.eye(len(x)), y)
    ranks = rank_scores(np.round(kernel(test, x) @ weights, 12))
    n, m = len(a) - i, len(b) - j
    return (labels(n, m, reps, rng) @ ranks - n * (n + 1) / 2) / (n * m)


def tail(null, score):
    return float(np.mean(null >= score))


def holm(p):
    order = np.argsort(p)
    adjusted = np.empty(len(p))
    adjusted[order] = np.minimum(
        1, np.maximum.accumulate(np.asarray(p)[order] * np.arange(len(p), 0, -1))
    )
    return adjusted


def compare(a, b, reps, rng):
    n, m = len(a), len(b)
    x = np.vstack((a, b))
    perm = labels(n, m, reps, rng)
    maxima, observed = ks(x, perm, n)
    z = standardized(x, x)
    w = np.where(perm, 1 / n, -1 / m)
    mmd = np.round(((w @ kernel(z, z)) * w).sum(1), 12)
    auc = classifier(a, b, reps, rng)
    scores = [maxima, mmd, auc]
    p = [tail(s, s[0]) for s in scores]
    return scores, p, holm(p), observed


def slices(a, b, cut, reps, rng):
    for low in (True, False):
        left = a[(a[:, 0] <= cut) == low, 1:]
        right = b[(b[:, 0] <= cut) == low, 1:]
        n, m = len(left), len(right)
        row = {"side": "lower" if low else "upper", "n": n, "m": m}
        if min(n, m) >= 8:
            maxima, obs = ks(np.vstack((left, right)), labels(n, m, reps, rng), n)
            row.update(
                ks=obs.tolist(),
                adjusted=[min(1.0, 2 * tail(maxima, v)) for v in obs],
                delta=(right.mean(0) - left.mean(0)).tolist(),
            )
        yield row


def histogram(a, b, bins=20):
    pooled = np.r_[a, b]
    low, high = pooled.min(), pooled.max()
    if low == high:
        low, high = low - 0.5, high + 0.5
    # Repeated edges are legitimate for adjacent floating-point values.
    edges = np.linspace(low, high, bins + 1)
    counts = np.histogram(pooled, bins=edges)[0]
    left = np.histogram(a, bins=edges)[0]
    return {
        "edges": edges.tolist(),
        "reference": left.tolist(),
        "incoming": (counts - left).tolist(),
    }


def review(a, b, features, seed, cut=None, reps=1199):
    rng = np.random.default_rng(seed)
    if cut is None:
        cut = float(np.median(np.r_[a[:, 0], b[:, 0]]))
    scores, p, adj, observed = compare(a, b, reps, rng)
    methods = []
    for name, s, raw, corrected in zip(METHODS, scores, p, adj):
        # Strict exceedance over the order statistic is equivalent to p <= .05.
        critical = np.sort(s)[-((reps + 1) // 20) - 1]
        methods.append(
            {
                "name": name,
                "stat": float(s[0]),
                "critical": float(critical),
                "p": raw,
                "holm": float(corrected),
            }
        )
    fields = []
    for k, name in enumerate(features):
        left, right = a[:, k], b[:, k]
        fields.append(
            dict(
                name=name,
                ks=float(observed[k]),
                adjusted=tail(scores[0], observed[k]),
                mean_a=float(left.mean()),
                mean_b=float(right.mean()),
                **histogram(left, right),
            )
        )
    return {
        "n": len(a),
        "m": len(b),
        "alarm": bool(min(adj) <= 0.05),
        "alpha": 0.05,
        "reps": reps,
        "seed": seed,
        "methods": methods,
        "features": fields,
        "cut": cut,
        "slices": list(slices(a, b, cut, reps, rng)),
    }
