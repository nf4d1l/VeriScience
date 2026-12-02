"""Command-line interface."""

import json
from pathlib import Path
from typing import Annotated

import typer

from .audit import run_audit
from .ingest import InputError
from .report import render_json, render_markdown

app = typer.Typer(no_args_is_help=True)
Output = Annotated[Path | None, typer.Option("--output", "-o")]


def _emit(content, output, inputs):
    if output is None:
        typer.echo(content, nl=False)
        return
    if any(output.resolve() == path.resolve()
           or (output.exists() and output.samefile(path)) for path in inputs):
        raise InputError("Output would overwrite an input file")
    output.write_bytes(content.encode("utf-8"))


def _fail(exc):
    typer.echo(f"Error: {exc}", err=True)
    raise typer.Exit(2) from exc


@app.command()
def audit(csv_file: Path, design_file: Path, output: Output = None):
    """Audit a CSV against an explicit design and write JSON."""
    try:
        result = run_audit(csv_file.read_bytes(), design_file.read_bytes())
        _emit(render_json(result), output, (csv_file, design_file))
    except (InputError, OSError) as exc:
        _fail(exc)
    if any(item["severity"] == "error" for item in result["findings"]):
        raise typer.Exit(1)


@app.command()
def report(audit_file: Path, output: Output = None):
    """Render a previously generated JSON audit as Markdown."""
    try:
        result = json.loads(audit_file.read_bytes())
        if not isinstance(result, dict) or result.get("report_version") != 1:
            raise InputError("Expected a version 1 VeriScience audit")
        _emit(render_markdown(result), output, (audit_file,))
    except (ValueError, OSError, KeyError, TypeError) as exc:
        _fail(exc)
