# VeriScience

VeriScience v0.1 audits tabular computational experiments and runs explicitly
declared statistical comparisons. It runs locally on CPU under the MIT license.

## Install and run

From the repository root with Python 3.12:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[dev]'
veriscience audit examples/clean.csv examples/design.json -o /tmp/veriscience-audit.json
veriscience report /tmp/veriscience-audit.json -o /tmp/veriscience-audit.md
streamlit run src/veriscience/dashboard.py
```

In Streamlit, upload `examples/clean.csv` and `examples/design.json`.
Select a comparison to see individual observations, distributions, and the
statistical summary. Download the full audit in JSON or Markdown.

The CLI writes to stdout when `--output` is omitted. Exit code 0 means the
command succeeded without audit errors. Exit code 1 means audit errors were
reported and JSON was still emitted. Exit code 2 indicates an input or I/O
failure. Warnings alone keep exit code 0.

## Input contract

The CSV must be UTF-8, with one observation per `(experiment, metric, seed)`.
Required columns are `experiment`, `metric`, `seed`, and `value`. Optional
columns are `pair_id`, `dataset_id`, and `sample_id`. Headers must be unique
and extra columns are rejected. Names and populated IDs must have no leading
or trailing whitespace. Seeds are decimal unsigned 32-bit integers. Values are
finite floats with magnitude at most `1e140`. IDs retain leading zeros.

Supply a version 1 JSON design using [examples/design.json](examples/design.json)
as a template. Declare the expected seed list for every comparison arm,
the significance level `alpha`, multiplicity correction, bootstrap
iterations (100–100,000), and unsigned 32-bit random seed. Specify each
comparison's name, metric, arms `a` and `b`, design, and test. A paired
comparison requires `paired_t` and a `pair_key` of `seed` or `pair_id`.
The declared key must be populated, unique within each arm, and have the same
values in both arms. An independent comparison uses `welch_t` or
`mann_whitney` and omits the pair key.

## Statistical interpretation and limitations

- Tests are two-sided and require at least two observations in each arm.
  Positive effects point toward arm A. Effects are Cohen's dz for paired
  differences, approximate Hedges' g using pooled variance for Welch, and
  rank-biserial correlation from U for Mann–Whitney.
- Mann–Whitney uses the asymptotic approximation with tie and continuity
  correction. Its p-value concerns ranks. Its accompanying interval
  estimates the mean difference, which is a separate estimand.
- Intervals are percentile bootstrap intervals at confidence level
  `1 - alpha`. Paired resampling preserves pairs and independent resampling
  draws within each arm. Intervals are pointwise and can be unreliable with
  small samples.
- All declared comparisons form one correction family. Holm, Bonferroni, and
  Benjamini–Hochberg are supported. Blocked tests occupy their prespecified slots
  using p=1 internally. Reported adjusted p-values belong to completed tests.
- Invalid rows and duplicate seeds block affected comparisons. Rows with
  invalid group identifiers block all comparisons. Missing and unexpected
  seeds or sample size discrepancies generate warnings. Incomplete pairs,
  insufficient samples, and degenerate t-tests block the comparison.
- A shared sample ID within a comparison flags potential overlap when dataset
  IDs agree or one is unavailable. The check depends on supplied identifiers.
  It cannot establish leakage, independence, or correct experimental design.
  The toolkit expects one aggregate measurement per seed and does not model
  repeated measures, clusters, or hierarchical data.
- Reports contain input hashes, analysis settings, and statistical library
  versions. Identical inputs in the same environment yield identical reports.
  Dependency upgrades can change numerical results. Reports can contain
  experiment and sample identifiers supplied in the input.

## Examples and development

`examples/defective.csv` includes a missing observation, a duplicate, an
invalid value, and a shared sample ID. Regenerate the committed datasets and
run the checks with:

```bash
python examples/generate.py
ruff check .
pytest -q
```

GitHub Actions runs Ruff and Pytest on Python 3.12. The Codespaces configuration
installs the development extra and forwards Streamlit port 8501.
