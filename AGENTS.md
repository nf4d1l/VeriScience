# VeriScience contributor guide

Use Python 3.12 and create an editable development installation with
`python -m pip install -e '.[dev]'`. Run `ruff check .` and `pytest -q`
before handing off changes.

Keep input validation, statistical methods, report rendering, and interfaces
in their respective modules. The CLI and dashboard share the audit engine.
Require explicit pairing metadata and validate one-to-one alignment. Test
statistical changes against SciPy or Statsmodels and document changes to the
input and report contracts. Keep fixtures synthetic and deterministic.
