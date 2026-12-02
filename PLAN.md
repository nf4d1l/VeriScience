# VeriScience v0.1 plan

1. Define a strict experiment CSV and versioned design JSON contract.
2. Validate input and audit observation identity, seeds, sample sizes, and dataset overlap.
3. Compare explicitly declared groups and export deterministic reports.
4. Expose the same audit through the CLI and Streamlit.
5. Verify the statistical results against reference implementations and document setup.

## Acceptance criteria

- Python 3.12 editable installation works with the development extra.
- Invalid schemas fail clearly. Known data defects produce machine-readable findings and invalid comparisons are blocked.
- Paired tests align by explicit keys. Independent Welch and Mann–Whitney tests use the declared samples.
- Tests check SciPy and Statsmodels parity, effect sizes, deterministic bootstrap intervals, report reproducibility, CLI commands, and dashboard uploads.
- Both interfaces export Markdown and JSON. The committed synthetic fixtures regenerate deterministically.
- Pytest and Ruff run locally and in GitHub Actions. Codespaces uses Python 3.12.
