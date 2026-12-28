"""Strictly bounded inputs and self-describing reports."""

import csv
import hashlib
import io
import json
import re
from detector import np, review
from samples import CASES, DATA, dataset, sample

SCHEMA = "soundings/1"
NOTES = {
    "null": "Two disjoint random samples from the same pool.",
    "weak": "Added 0.35 development SD to incoming Extent.",
    "strong": "Added 0.80 development SD to incoming Extent.",
    "local": "Added 1 development SD to incoming Extent only at or below the Area cut.",
    "shuffle": "Shuffled incoming Perimeter, keeping its values but breaking associations.",
}
CREDITS = {
    "bean": "Dry Bean · Koklu & Ozkan · https://doi.org/10.24432/C50S4B",
    "raisin": "Raisin · Çinar, Koklu & Tasdemir · https://doi.org/10.24432/C5660T",
}


def encode(data):
    return json.dumps(
        data, ensure_ascii=False, allow_nan=False, sort_keys=True, indent=2
    ).encode()


def table(raw):
    if not isinstance(raw, str) or len(raw) > 100000:
        raise ValueError("Each CSV must contain at most 100,000 characters.")
    try:
        rows = csv.reader(io.StringIO(raw.lstrip("\ufeff"), newline=""), strict=True)
        names = [s.strip() for s in next(rows, [])]
        if (
            not 2 <= len(names) <= 12
            or len(set(s.casefold() for s in names)) != len(names)
            or any(not re.fullmatch(r"[A-Za-z][ A-Za-z0-9_.-]{0,31}", s) for s in names)
        ):
            raise ValueError(
                "Use 2–12 distinct headers starting with a letter. Use plain English letters, digits, spaces, periods, hyphens or underscores, up to 32 characters."
            )
        values = []
        for i, row in enumerate(rows, 2):
            if len(row) != len(names):
                raise ValueError(f"Check the column count on line {i}.")
            try:
                numbers = [float(v) for v in row]
                if not all(abs(v) <= 1e9 for v in numbers):
                    raise ValueError()
            except ValueError:
                raise ValueError(
                    f"Line {i} needs numeric values between −1 billion and 1 billion, with no blanks."
                ) from None
            values.append(numbers)
        if not 16 <= len(values) <= 256:
            raise ValueError("Use 16–256 data rows per CSV.")
        return names, np.array(values)
    except csv.Error:
        raise ValueError("Invalid CSV quoting.") from None


def build(spec):
    if (
        not isinstance(spec, dict)
        or type(spec.get("seed")) != int
        or not 0 <= spec["seed"] <= 2**31 - 1
    ):
        raise ValueError("Seed must be an integer between 0 and 2147483647.")
    seed = spec["seed"]
    if set(spec) == {"reference", "incoming", "seed"}:
        names, a = table(spec["reference"])
        other, b = table(spec["incoming"])
        if names != other:
            raise ValueError("Use identical column names and order in both files.")
        inputs = {
            key: hashlib.sha256(spec[key].encode()).hexdigest()
            for key in ("reference", "incoming")
        }
        source = {"dataset": "custom", "sha256": inputs, "seed": seed}
        title = "CSV comparison"
        cut = None
        description = (
            "Uploaded samples. The first column defines slices at the pooled median."
        )
        credit = "User-supplied CSV pair"
    elif set(spec) == {"dataset", "case", "n", "seed"}:
        name, case, n = spec["dataset"], spec["case"], spec["n"]
        if (
            not isinstance(name, str)
            or name not in DATA
            or not isinstance(case, str)
            or case not in CASES
            or type(n) != int
            or n not in (32, 64, 128)
        ):
            raise ValueError("Choose a supported dataset, case and sample size.")
        names, _, cut, sd, digest = dataset(name)
        a, b = sample(name, case, n, np.random.default_rng([seed, 1]))
        source = dict(**spec, sha256=digest, extent_sd=sd)
        title = DATA[name][0] + " / " + CASES[case]
        description = NOTES.get(
            case,
            f"{DATA[name][1]} vs {DATA[name][2]}. Variety labels excluded. This is a group comparison, not a time series.",
        )
        credit = (
            CREDITS[name]
            + " · adapted UCI measurements · https://creativecommons.org/licenses/by/4.0/"
        )
    else:
        raise ValueError("Provide one complete comparison.")
    return dict(
        schema=SCHEMA,
        numpy=np.__version__,
        source=source,
        title=title,
        description=description,
        credit=credit,
        interpretation="Holm over three permutation tests at 5%. Critical values are individual 5% boundaries (strict exceedance). Feature p uses max KS. Slice p uses within-slice max KS times two. Diagnostics are separate from the alarm. Delta is incoming minus reference. Assumes exchangeable rows under the null. A non-rejection does not establish equality.",
        **review(a, b, names, seed, cut),
    )


def replay(report, reference=None, incoming=None):
    source = report["source"]
    if source["dataset"] == "custom":
        if not (reference and incoming):
            raise ValueError("Supply both original CSV files.")
        spec = {
            "reference": reference.read_bytes().decode(),
            "incoming": incoming.read_bytes().decode(),
            "seed": source["seed"],
        }
    else:
        spec = {k: source[k] for k in ("dataset", "case", "n", "seed")}
    if encode(report) != encode(build(spec)):
        raise ValueError("Replay differs from saved results.")
