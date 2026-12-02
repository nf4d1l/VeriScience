"""Statistical comparisons with direction A minus B."""

import numpy as np
from scipy import stats


def _bootstrap(a, b, paired, alpha, iterations, seed):
    rng = np.random.default_rng(seed)
    estimates = np.empty(iterations)
    # Keep temporary resamples bounded even for large input arrays.
    batch_size = max(1, min(256, 250_000 // max(len(a), len(b))))
    sample = a - b if paired else a
    for start in range(0, iterations, batch_size):
        count = min(batch_size, iterations - start)
        left = rng.choice(sample, size=(count, len(sample))).mean(axis=1)
        if not paired:
            left -= rng.choice(b, size=(count, len(b))).mean(axis=1)
        estimates[start:start + count] = left
    return np.quantile(estimates, [alpha / 2, 1 - alpha / 2]).tolist()


def compare(a, b, test, *, alpha, iterations, seed):
    """Evaluate a two-sided test and bootstrap the mean difference."""
    paired = test == "paired_t"
    if test == "mann_whitney":
        result = stats.mannwhitneyu(a, b, alternative="two-sided", method="asymptotic")
        effect = 2 * result.statistic / (len(a) * len(b)) - 1
        effect_name = "rank_biserial"
    elif paired:
        delta = a - b
        spread = delta.std(ddof=1)
        if spread == 0:
            raise ValueError("Paired differences have zero variance")
        result = stats.ttest_rel(a, b)
        effect = delta.mean() / spread
        effect_name = "cohen_dz"
    else:
        va, vb = a.var(ddof=1), b.var(ddof=1)
        if va == 0 and vb == 0:
            raise ValueError("Both arms have zero variance")
        result = stats.ttest_ind(a, b, equal_var=False)
        degrees = len(a) + len(b) - 2
        pooled = np.sqrt(((len(a) - 1) * va + (len(b) - 1) * vb) / degrees)
        correction = 1 - 3 / (4 * degrees - 1)
        effect = correction * (a.mean() - b.mean()) / pooled
        effect_name = "hedges_g_approximate"
    if not np.isfinite([result.statistic, result.pvalue, effect]).all():
        raise ValueError("Test statistic, p-value, or effect size is undefined")
    return {
        "statistic": float(result.statistic),
        "p_value": float(result.pvalue),
        "mean_a": float(a.mean()),
        "mean_b": float(b.mean()),
        "mean_difference": float(a.mean() - b.mean()),
        "effect": {"name": effect_name, "value": float(effect)},
        "mean_difference_ci": _bootstrap(a, b, paired, alpha, iterations, seed),
    }
