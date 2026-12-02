"""Run with streamlit run src/veriscience/dashboard.py."""

import plotly.express as px
import streamlit as st

from veriscience.audit import run_audit
from veriscience.ingest import InputError, load_csv
from veriscience.report import render_json, render_markdown


@st.cache_data(max_entries=4)
def analyze(csv_bytes, design_bytes):
    audit = run_audit(csv_bytes, design_bytes)
    frame, _ = load_csv(csv_bytes)
    return audit, frame


def main():
    st.set_page_config(page_title="VeriScience", layout="wide")
    st.title("VeriScience")
    csv_file = st.file_uploader("Experiment observations", type="csv")
    design_file = st.file_uploader("Experimental design", type="json")
    if csv_file is None or design_file is None:
        st.info("Upload a CSV and its design JSON to run an audit.")
        return
    try:
        audit, frame = analyze(csv_file.getvalue(), design_file.getvalue())
    except InputError as exc:
        st.error(str(exc))
        return

    results = {item["name"]: item for item in audit["comparisons"]}
    name = st.selectbox("Comparison", list(results))
    selected = results[name]
    a, b, metric = (selected[key] for key in ("a", "b", "metric"))
    st.subheader(metric)
    st.dataframe([{
        "Arm A": a, "Arm B": b, "Design": selected["design"], "Test": selected["test"],
        "Status": selected["status"], "n A": selected["n_a"], "n B": selected["n_b"],
    }], hide_index=True)
    if selected["status"] == "ok":
        effect = selected["effect"]
        low, high = selected["mean_difference_ci"]
        st.dataframe([{
            "Statistic": selected["statistic"], "p": selected["p_value"],
            "Adjusted p": selected["p_adjusted"], "Reject": selected["reject"],
            "Mean A": selected["mean_a"], "Mean B": selected["mean_b"],
            "Mean difference": selected["mean_difference"],
            "CI lower": low, "CI upper": high, "Effect": effect["name"],
            "Effect value": effect["value"],
        }], hide_index=True)
    subset = frame[frame["experiment"].isin([a, b]) & frame["metric"].eq(metric)]
    if not subset.empty:
        st.plotly_chart(px.box(subset, x="experiment", y="value", points="all",
                               hover_data=["seed"], category_orders={"experiment": [a, b]}))
    st.subheader("Audit findings")
    if audit["findings"]:
        st.json(audit["findings"], expanded=False)
    else:
        st.write("No findings.")
    left, right = st.columns(2)
    left.download_button("Download JSON", render_json(audit), "audit.json", "application/json")
    right.download_button("Download Markdown", render_markdown(audit), "audit.md", "text/markdown")


if __name__ == "__main__":
    main()
