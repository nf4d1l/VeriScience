"""Parse the experiment CSV and explicit design metadata."""

import csv
import io
import json
import math
import re
from dataclasses import dataclass

import pandas as pd

REQUIRED = {"experiment", "metric", "seed", "value"}
OPTIONAL = {"pair_id", "dataset_id", "sample_id"}
TESTS = {"paired_t", "welch_t", "mann_whitney"}
METHODS = {"holm", "bonferroni", "fdr_bh"}


class InputError(ValueError):
    """Input violates the experiment contract."""


@dataclass(frozen=True)
class Comparison:
    name: str
    metric: str
    a: str
    b: str
    design: str
    test: str
    pair_key: str | None = None


@dataclass(frozen=True)
class Design:
    comparisons: tuple[Comparison, ...]
    expected_seeds: dict
    correction: str
    alpha: float
    bootstrap_iterations: int
    random_seed: int


def _object(items):
    result = {}
    for key, value in items:
        if key in result:
            raise InputError(f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def _identifier(value):
    return isinstance(value, str) and bool(value) and value == value.strip()


def _seed(value):
    return type(value) is int and 0 <= value <= 2**32 - 1


def load_design(raw: bytes) -> Design:
    try:
        data = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=_object)
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise InputError(f"Invalid design JSON: {exc}") from exc
    fields = {
        "schema_version", "comparisons", "expected_seeds", "correction",
        "alpha", "bootstrap_iterations", "random_seed",
    }
    if not isinstance(data, dict) or set(data) != fields:
        raise InputError(f"Design must contain exactly these fields: {', '.join(sorted(fields))}")
    if type(data["schema_version"]) is not int or data["schema_version"] != 1:
        raise InputError("schema_version must be 1")
    alpha = data["alpha"]
    if type(alpha) not in (int, float) or not 0 < alpha < 1:
        raise InputError("alpha must be between 0 and 1")
    if not isinstance(data["correction"], str) or data["correction"] not in METHODS:
        raise InputError("correction must be holm, bonferroni, or fdr_bh")
    iterations = data["bootstrap_iterations"]
    if type(iterations) is not int or not 100 <= iterations <= 100_000:
        raise InputError("bootstrap_iterations must be an integer between 100 and 100000")
    if not _seed(data["random_seed"]):
        raise InputError("random_seed must be an unsigned 32-bit integer")
    seeds = data["expected_seeds"]
    if not isinstance(seeds, dict) or not seeds:
        raise InputError("expected_seeds must map experiment names to seed lists")
    for name, values in seeds.items():
        if (not _identifier(name) or not isinstance(values, list) or not values
                or not all(map(_seed, values)) or len(values) != len(set(values))):
            raise InputError(f"Invalid expected seed list for {name!r}")

    entries = data["comparisons"]
    if not isinstance(entries, list) or not entries:
        raise InputError("comparisons must be a nonempty list")
    comparisons = []
    names = set()
    required = {"name", "metric", "a", "b", "design", "test"}
    for entry in entries:
        if not isinstance(entry, dict) or set(entry) not in (required, required | {"pair_key"}):
            raise InputError("Each comparison requires name, metric, a, b, design, and test")
        if not all(_identifier(value) for value in entry.values()):
            raise InputError("Comparison fields must be nonempty strings without outer whitespace")
        comp = Comparison(**entry)
        if comp.name in names or comp.a == comp.b or not {comp.a, comp.b} <= seeds.keys():
            raise InputError("Comparison names must be unique and reference distinct declared arms")
        if comp.design == "paired":
            if comp.test != "paired_t" or comp.pair_key not in {"seed", "pair_id"}:
                raise InputError("Paired design requires paired_t and pair_key seed or pair_id")
        elif comp.design == "independent":
            if comp.test not in TESTS - {"paired_t"} or comp.pair_key is not None:
                raise InputError("Independent design requires welch_t or mann_whitney")
        else:
            raise InputError("Design must be paired or independent")
        names.add(comp.name)
        comparisons.append(comp)
    return Design(tuple(comparisons), seeds, data["correction"], alpha, iterations,
                  data["random_seed"])


def finding(code, severity, **details):
    return {"code": code, "severity": severity, **details}


def load_csv(raw: bytes) -> tuple[pd.DataFrame, list[dict]]:
    records = []
    findings = []
    try:
        reader = csv.reader(io.StringIO(raw.decode("utf-8-sig"), newline=""), strict=True)
        header = next(reader, [])
        if (len(set(header)) != len(header) or not REQUIRED <= set(header)
                or not set(header) <= REQUIRED | OPTIONAL):
            raise InputError("CSV requires experiment, metric, seed, value. "
                             "Optional columns are pair_id, dataset_id, sample_id.")
        for number, fields in enumerate(reader, start=2):
            if len(fields) != len(header):
                raise InputError(f"CSV record {number} has the wrong number of fields")
            row = dict(zip(header, fields, strict=True))
            bad = [key for key in ("experiment", "metric") if not _identifier(row[key])]
            seed = row["seed"]
            if re.fullmatch(r"[0-9]{1,10}", seed) and _seed(int(seed)):
                row["seed"] = int(seed)
            else:
                bad.append("seed")
            try:
                # This bound leaves headroom for squared deviations in float64.
                value = float(row["value"])
                if not math.isfinite(value) or abs(value) > 1e140:
                    raise ValueError
                row["value"] = value
            except ValueError:
                bad.append("value")
            bad.extend(key for key in sorted(OPTIONAL & row.keys())
                       if row[key] and not _identifier(row[key]))
            if bad:
                findings.append(finding("invalid_value", "error", record=number,
                                        experiment=row["experiment"], metric=row["metric"],
                                        fields=bad))
                continue
            records.append({**row, "record": number})
    except (UnicodeError, csv.Error) as exc:
        raise InputError(f"Invalid CSV: {exc}") from exc
    if not records and not findings:
        raise InputError("CSV has no observations")
    return pd.DataFrame(records, columns=[*header, "record"]), findings
