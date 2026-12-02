import json

import numpy as np
import pytest
from scipy import stats
from statsmodels.stats.meta_analysis import effectsize_smd
from statsmodels.stats.multitest import multipletests

from veriscience.audit import run_audit
from veriscience.report import render_json, render_markdown
from veriscience.statistics import compare


@pytest.mark.parametrize("correction", ["holm", "bonferroni", "fdr_bh"])
def test_reference_statistics(inputs, correction):
    design = json.loads(inputs["design.json"])
    design["correction"] = correction
    audit = run_audit(inputs["clean.csv"], json.dumps(design).encode())
    assert audit["findings"] == []
    paired, welch, ranks = audit["comparisons"]
    a = np.array([0.69, 0.74, 0.69, 0.75, 0.73, 0.74])
    b = np.array([0.64, 0.71, 0.66, 0.70, 0.69, 0.73])
    delta = a - b
    assert paired["effect"]["value"] == pytest.approx(delta.mean() / delta.std(ddof=1))
    x, y = np.array([10, 11, 12, 14, 9, 13]), np.array([14, 15, 13, 16, 16, 12])
    effect, _ = effectsize_smd(x.mean(), x.std(ddof=1), len(x),
                              y.mean(), y.std(ddof=1), len(y))
    assert welch["effect"]["value"] == pytest.approx(effect)
    references = [
        stats.ttest_rel(a, b),
        stats.ttest_ind(x, y, equal_var=False),
        stats.mannwhitneyu(x, y, alternative="two-sided", method="asymptotic"),
    ]
    assert ranks["effect"]["value"] == pytest.approx(2 * references[2].statistic / 36 - 1)
    rejected, adjusted, *_ = multipletests(
        [ref.pvalue for ref in references], alpha=0.05, method=correction
    )
    for item, ref, reject, p_value in zip(
        audit["comparisons"], references, rejected, adjusted, strict=True
    ):
        assert item["statistic"] == pytest.approx(ref.statistic)
        assert item["p_value"] == pytest.approx(ref.pvalue)
        assert item["p_adjusted"] == pytest.approx(p_value)
        assert item["reject"] == reject


@pytest.mark.parametrize("test", ["paired_t", "welch_t"])
def test_bootstrap_matches_scipy_percentile(test):
    # With one batch the two implementations draw the same indices.
    a, b = np.array([1., 2., 9., 11.]), np.array([0., 2., 3., 4.])
    paired = test == "paired_t"
    samples = (a - b,) if paired else (a, b)

    def statistic(*samples, axis):
        means = [sample.mean(axis=axis) for sample in samples]
        return means[0] if len(means) == 1 else means[0] - means[1]

    reference = stats.bootstrap(samples, statistic, method="percentile", n_resamples=200,
                                confidence_level=0.9, random_state=np.random.default_rng(42))
    actual = compare(a, b, test, alpha=0.1, iterations=200, seed=42)
    assert actual["mean_difference_ci"] == pytest.approx(reference.confidence_interval)


def test_defective_data_and_deterministic_reports(inputs):
    def run():
        return run_audit(inputs["defective.csv"], inputs["design.json"])

    audit = run()
    assert {finding["code"] for finding in audit["findings"]} == {
        "missing_seeds", "duplicate_observations", "invalid_value",
        "potential_dataset_overlap", "inconsistent_sample_size",
    }
    assert all(item["status"] == "blocked" for item in audit["comparisons"])
    assert render_json(audit) == render_json(run())
    assert render_markdown(audit) == render_markdown(run())
    assert json.loads(render_json(audit))["inputs"] == audit["inputs"]


def test_explicit_pair_ids_align_and_unmatched_block(inputs):
    design = json.loads(inputs["design.json"])
    design["comparisons"] = [dict(design["comparisons"][0], pair_key="pair_id")]
    csv = (b"experiment,metric,seed,value,pair_id\n"
           b"baseline,accuracy,1,1,p2\nbaseline,accuracy,2,2,p1\n"
           b"candidate,accuracy,1,5,p1\ncandidate,accuracy,2,1,p2\n")
    metadata = json.dumps(design).encode()
    result = run_audit(csv, metadata)["comparisons"][0]
    assert result["statistic"] == pytest.approx(stats.ttest_rel([5, 1], [2, 1]).statistic)
    audit = run_audit(csv.replace(b"2,1,p2", b"2,1,p3"), metadata)
    assert audit["comparisons"][0]["status"] == "blocked"
    assert any(item["code"] == "unmatched_pairs" for item in audit["findings"])


def test_blocked_test_keeps_correction_slot(inputs):
    csv = inputs["clean.csv"].replace(b"candidate,accuracy,6,0.74", b"candidate,accuracy,6,NaN")
    audit = run_audit(csv, inputs["design.json"])
    paired, welch, ranks = audit["comparisons"]
    assert paired["status"] == "blocked"
    adjusted = multipletests([1, welch["p_value"], ranks["p_value"]], method="holm")[1]
    assert [welch["p_adjusted"], ranks["p_adjusted"]] == pytest.approx(adjusted[1:])


@pytest.mark.parametrize("test", ["paired_t", "welch_t"])
def test_constant_t_tests_undefined(test):
    with pytest.raises(ValueError, match="variance"):
        compare(np.ones(3), np.ones(3), test, alpha=0.05, iterations=100, seed=0)
