"""Audit observations and run only explicitly declared comparisons."""

import hashlib
from dataclasses import asdict
from importlib.metadata import version

from statsmodels.stats.multitest import multipletests

from . import __version__
from .ingest import finding, load_csv, load_design
from .statistics import compare


def _overlaps(a, b, comp):
    if "sample_id" not in a:
        return
    # Collect dataset context by sample ID and keep empty context as unknown.
    def contexts(frame):
        result = {}
        datasets = frame["dataset_id"] if "dataset_id" in frame else [""] * len(frame)
        for sample, dataset in zip(frame["sample_id"], datasets, strict=True):
            if sample:
                result.setdefault(sample, set()).add(dataset)
        return result

    left, right = contexts(a), contexts(b)
    shared = []
    for sample in sorted(left.keys() & right.keys()):
        if left[sample] & right[sample] or "" in left[sample] | right[sample]:
            shared.append(sample)
    if shared:
        yield finding("potential_dataset_overlap", "warning", comparison=comp.name,
                      matching_sample_count=len(shared), example_sample_ids=shared[:10])


def _paired(a, b, comp, findings):
    key = comp.pair_key
    if key not in a or any(frame[key].eq("").any() or frame[key].duplicated().any()
                           for frame in (a, b)):
        findings.append(finding("invalid_pair_keys", "error", comparison=comp.name, key=key))
        return None
    a, b = a.set_index(key).sort_index(), b.set_index(key).sort_index()
    missing_from_a = sorted(set(b.index) - set(a.index))
    missing_from_b = sorted(set(a.index) - set(b.index))
    if missing_from_a or missing_from_b:
        findings.append(finding("unmatched_pairs", "error", comparison=comp.name,
                                missing_from_a=missing_from_a, missing_from_b=missing_from_b))
        return None
    return a["value"].to_numpy(), b["value"].to_numpy()


def run_audit(csv_bytes: bytes, design_bytes: bytes) -> dict:
    design = load_design(design_bytes)
    frame, findings = load_csv(csv_bytes)
    invalid_rows = list(findings)
    groups = dict(tuple(frame.groupby(["experiment", "metric"], sort=True)))
    empty = frame.iloc[:0]
    declared = {(arm, comp.metric) for comp in design.comparisons for arm in (comp.a, comp.b)}
    blocked_groups = set()
    for arm, metric in sorted(declared | groups.keys()):
        group = groups.get((arm, metric), empty)
        observed = set(group["seed"])
        expected = design.expected_seeds.get(arm)
        if expected is None:
            findings.append(finding("undeclared_experiment", "warning", experiment=arm,
                                    metric=metric))
        else:
            missing = sorted(set(expected) - observed)
            unexpected = sorted(observed - set(expected))
            for code, seeds in (("missing_seeds", missing), ("unexpected_seeds", unexpected)):
                if seeds:
                    findings.append(finding(code, "warning", experiment=arm,
                                            metric=metric, seeds=seeds))
            if len(group) != len(expected):
                findings.append(finding("inconsistent_sample_size", "warning", experiment=arm,
                                        metric=metric, observed=len(group),
                                        expected=len(expected)))
        duplicate = group[group["seed"].duplicated(keep=False)]
        if not duplicate.empty:
            blocked_groups.add((arm, metric))
            findings.append(finding("duplicate_observations", "error", experiment=arm,
                                    metric=metric, records=duplicate["record"].tolist()))

    results = []
    for comp in design.comparisons:
        keys = {(comp.a, comp.metric), (comp.b, comp.metric)}
        a = groups.get((comp.a, comp.metric), empty).sort_values("seed")
        b = groups.get((comp.b, comp.metric), empty).sort_values("seed")
        result = {**asdict(comp), "n_a": len(a), "n_b": len(b), "status": "blocked"}
        results.append(result)
        findings.extend(_overlaps(a, b, comp))
        if len(a) != len(b):
            findings.append(finding("inconsistent_sample_size", "warning", comparison=comp.name,
                                    n_a=len(a), n_b=len(b)))
        if min(len(a), len(b)) < 2:
            findings.append(finding("insufficient_observations", "error", comparison=comp.name))
            continue
        if keys & blocked_groups or any(
            (row["experiment"], row["metric"]) in keys
            or not row["experiment"].strip() or not row["metric"].strip()
            or row["experiment"] != row["experiment"].strip()
            or row["metric"] != row["metric"].strip()
            for row in invalid_rows
        ):
            continue
        samples = (_paired(a, b, comp, findings) if comp.design == "paired"
                   else (a["value"].to_numpy(), b["value"].to_numpy()))
        if samples is None:
            continue
        try:
            stats = compare(*samples, comp.test, alpha=design.alpha,
                            iterations=design.bootstrap_iterations, seed=design.random_seed)
        except ValueError as exc:
            findings.append(finding("undefined_test", "error", comparison=comp.name,
                                    reason=str(exc)))
            continue
        result.update(stats, status="ok")

    successful = [result for result in results if result["status"] == "ok"]
    if successful:
        # Keep the prespecified family size when an input defect blocks a test.
        p_values = [result.get("p_value", 1.0) for result in results]
        rejected, adjusted, _, _ = multipletests(
            p_values, alpha=design.alpha, method=design.correction
        )
        for result, reject, p_value in zip(results, rejected, adjusted, strict=True):
            if result["status"] == "ok":
                result.update(p_adjusted=float(p_value), reject=bool(reject))
    return {
        "report_version": 1,
        "software": {"veriscience": __version__, **{
            name: version(name) for name in ("numpy", "pandas", "scipy", "statsmodels")
        }},
        "inputs": {"csv_sha256": hashlib.sha256(csv_bytes).hexdigest(),
                   "design_sha256": hashlib.sha256(design_bytes).hexdigest()},
        "design": {"schema_version": 1, **asdict(design)},
        "valid_observations": len(frame),
        "findings": findings,
        "comparisons": results,
    }
