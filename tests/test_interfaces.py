from io import BytesIO
from pathlib import Path

import streamlit as st
from streamlit.testing.v1 import AppTest
from typer.testing import CliRunner

from veriscience.cli import app

ROOT = Path(__file__).resolve().parents[1]


def test_cli_report_and_exit_codes(tmp_path, inputs):
    runner = CliRunner()
    for filename, content in inputs.items():
        (tmp_path / filename).write_bytes(content)
    clean, defective, design, audit, report = [
        str(tmp_path / name)
        for name in ("clean.csv", "defective.csv", "design.json", "audit.json", "audit.md")
    ]
    assert runner.invoke(app, ["audit", clean, design, "-o", audit]).exit_code == 0
    assert runner.invoke(app, ["report", audit, "-o", report]).exit_code == 0
    assert "Accuracy paired" in Path(report).read_text()
    assert runner.invoke(app, ["audit", clean, design, "-o", clean]).exit_code == 2
    assert Path(clean).read_bytes() == inputs["clean.csv"]
    assert runner.invoke(app, ["audit", defective, design, "-o", audit]).exit_code == 1
    assert "invalid_value" in Path(audit).read_text()
    assert runner.invoke(app, ["audit", report, design]).exit_code == 2
    assert runner.invoke(app, ["report", design]).exit_code == 2


def test_dashboard_upload_and_exports(monkeypatch, inputs):
    script = str(ROOT / "src/veriscience/dashboard.py")
    initial = AppTest.from_file(script).run()
    assert initial.info and not initial.exception
    uploads = {
        "Experiment observations": inputs["clean.csv"],
        "Experimental design": inputs["design.json"],
    }
    monkeypatch.setattr(st, "file_uploader", lambda label, **_: BytesIO(uploads[label]))
    page = AppTest.from_file(script).run()
    assert not page.exception
    assert page.selectbox[0].value == "Accuracy paired"
    assert len(page.get("plotly_chart")) == 1
    assert [button.proto.label for button in page.get("download_button")] == [
        "Download JSON", "Download Markdown",
    ]
    page.selectbox[0].select("Latency Welch").run()
    assert page.subheader[0].value == "latency"
    uploads["Experimental design"] = b"{}"
    page.run()
    assert page.error and not page.exception


def test_fixture_regeneration(tmp_path, inputs):
    import runpy

    generate = runpy.run_path(str(ROOT / "examples/generate.py"))["generate"]
    generate(tmp_path)
    for name, content in inputs.items():
        assert (tmp_path / name).read_bytes() == content
