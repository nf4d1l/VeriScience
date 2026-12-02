from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def inputs():
    examples = ROOT / "examples"
    return {name: (examples / name).read_bytes()
            for name in ("clean.csv", "defective.csv", "design.json")}
