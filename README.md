<div align="center">

# VeriScience

### Catch experiment errors before they become conclusions.

Audit computational experiments, compare results using your declared design,
and share a report that records exactly what ran.

**Python 3.12** · **MIT licensed** · **Runs locally on CPU**

[Quickstart](#quickstart) · [See an audit](#see-an-audit) · [Dashboard](#dashboard) · [Input contract](#input-contract)

</div>

## From experiment to audit

```mermaid
flowchart LR
    CSV["Experiment CSV"] --> Audit["Validate and audit"]
    Design["Design JSON"] --> Audit
    Audit --> Tests["Run declared comparisons"]
    Audit --> Findings["Flag data issues"]
    Tests --> Report["JSON and Markdown reports"]
    Findings --> Report
```

- **Find data problems early.** Check for missing seeds, duplicate observations,
  invalid values, inconsistent sample sizes, and possible sample overlap.
- **Make the design explicit.** Choose a paired t-test, independent Welch t-test,
  or Mann–Whitney U test. Paired comparisons require a declared matching key.
- **Give results context.** Report effect sizes, bootstrap intervals, adjusted
  p-values, input fingerprints, and statistical library versions.

## Quickstart

From the repository root with Python 3.12, install VeriScience and audit the
included clean experiment.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
veriscience audit examples/clean.csv examples/design.json -o audit.json
veriscience report audit.json -o audit.md
```

Open `audit.md` for the readable report or use `audit.json` in a script.
Omit `--output` to write to stdout.

## See an audit

The [clean synthetic experiment](examples/clean.csv) has 24 observations across
two metrics. These results come from the included [design](examples/design.json).
Intervals are 95% bootstrap intervals for the candidate-minus-baseline mean difference.

| Comparison | Test | Holm-adjusted p | Mean difference interval |
| --- | --- | ---: | ---: |
| Accuracy | Paired t-test | 0.0072 | [0.0233, 0.0450] |
| Latency | Welch t-test | 0.0386 | [−4.667, −1.000] |
| Latency | Mann–Whitney U | 0.0386 | [−4.667, −1.000] |

Run the same design against the [defective fixture](examples/defective.csv) to
see missing seeds, a duplicate, an invalid value, sample-size discrepancies,
and potential sample overlap in the report.

```bash
veriscience audit examples/defective.csv examples/design.json -o defective-audit.json
```

| Exit code | Meaning |
| --- | --- |
| `0` | Audit completed without errors. Warnings may be present. |
| `1` | Audit found errors and wrote a JSON report. |
| `2` | Input or I/O failure. |

## Dashboard

```bash
streamlit run src/veriscience/dashboard.py
```

Upload `examples/clean.csv` and `examples/design.json`. Select a comparison
to explore its box plot and individual observations alongside the statistical
summary. Download the full audit in JSON or Markdown.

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

## Contributing

Install the development tools, regenerate the deterministic fixtures, and run
the same checks as GitHub Actions.

```bash
python -m pip install -e '.[dev]'
python examples/generate.py
ruff check .
pytest -q
```

Codespaces installs the development extra and forwards Streamlit port 8501.
See the [contributor guide](AGENTS.md) and [MIT license](LICENSE).
