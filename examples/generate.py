"""Generate known-good and deliberately defective audit inputs."""

import csv
import json
from pathlib import Path


def generate(directory: Path):
    design = {
        "schema_version": 1,
        "expected_seeds": {"baseline": list(range(1, 7)), "candidate": list(range(1, 7))},
        "comparisons": [
            {"name": "Accuracy paired", "metric": "accuracy", "a": "candidate", "b": "baseline",
             "design": "paired", "test": "paired_t", "pair_key": "seed"},
            {"name": "Latency Welch", "metric": "latency", "a": "candidate", "b": "baseline",
             "design": "independent", "test": "welch_t"},
            {"name": "Latency ranks", "metric": "latency", "a": "candidate", "b": "baseline",
             "design": "independent", "test": "mann_whitney"},
        ],
        "alpha": 0.05,
        "correction": "holm",
        "bootstrap_iterations": 2000,
        "random_seed": 2026,
    }
    (directory / "design.json").write_bytes((json.dumps(design, indent=2) + "\n").encode())
    rows = []
    for metric, arm, values in (
        ("accuracy", "baseline", [0.64, 0.71, 0.66, 0.70, 0.69, 0.73]),
        ("accuracy", "candidate", [0.69, 0.74, 0.69, 0.75, 0.73, 0.74]),
        ("latency", "baseline", [14, 15, 13, 16, 16, 12]),
        ("latency", "candidate", [10, 11, 12, 14, 9, 13]),
    ):
        for seed, value in enumerate(values, start=1):
            rows.append([arm, metric, seed, value, "synthetic", f"{metric}-{arm}-{seed}"])
    defective = [row.copy() for row in rows]
    defective.pop(11)
    defective.append(defective[0].copy())
    defective[12][3] = "NaN"
    defective[17][5] = defective[11][5]
    for name, observations in (("clean", rows), ("defective", defective)):
        with (directory / f"{name}.csv").open("w", newline="", encoding="utf-8") as file:
            writer = csv.writer(file, lineterminator="\n")
            writer.writerow(["experiment", "metric", "seed", "value", "dataset_id", "sample_id"])
            writer.writerows(observations)


if __name__ == "__main__":
    generate(Path(__file__).resolve().parent)
