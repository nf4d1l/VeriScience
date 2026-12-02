"""Render an audit as deterministic JSON or Markdown."""

import html
import json


def render_json(audit: dict) -> str:
    return json.dumps(audit, sort_keys=True, indent=2, allow_nan=False) + "\n"


def _cell(value):
    return html.escape(str(value)).replace("|", "&#124;").replace("\n", " ").replace("\r", " ")


def render_markdown(audit: dict) -> str:
    design = audit["design"]
    lines = [
        "# VeriScience audit", "",
        f"Valid observations: {audit['valid_observations']}",
        f"Correction: {design['correction']} (alpha {design['alpha']})",
        "", "## Comparisons", "",
        "| Comparison | Test | n A | n B | Statistic | p | Adjusted p | Effect | Mean Δ CI |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: | --- | --- |",
    ]
    for item in audit["comparisons"]:
        cells = [item["name"], item["test"], item["n_a"], item["n_b"]]
        if item["status"] == "ok":
            cells.extend(f"{item[key]:.6g}" for key in ("statistic", "p_value", "p_adjusted"))
            effect = item["effect"]
            cells.append(f"{effect['name']} = {effect['value']:.6g}")
            cells.append(", ".join(f"{value:.6g}" for value in item["mean_difference_ci"]))
        else:
            cells.extend(["Blocked", "", "", "", ""])
        lines.append("| " + " | ".join(map(_cell, cells)) + " |")
    lines += ["", "## Findings", ""]
    for item in audit["findings"]:
        details = {key: val for key, val in item.items() if key not in {"code", "severity"}}
        lines.append(f"- **{item['severity']} · {item['code']}** {_cell(json.dumps(details))}")
    if not audit["findings"]:
        lines.append("No findings.")
    lines += ["", "## Reproducibility record", "", "~~~json"]
    lines.append(render_json(audit).rstrip())
    lines += ["~~~", ""]
    return "\n".join(lines)
