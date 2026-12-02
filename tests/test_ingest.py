import json

import pytest

from veriscience.ingest import InputError, load_csv, load_design


@pytest.mark.parametrize("raw", [
    b"experiment,metric,seed,seed,value\na,m,1,1,2",
    b"experiment,metric,seed,value,unknown\na,m,1,2,x",
    b"experiment,metric,seed,value\na,m,1",
    b'experiment,metric,seed,value\na,m,1,"2',
    b"experiment,metric,seed,value\n",
    b"\xff",
])
def test_invalid_schema(raw):
    with pytest.raises(InputError):
        load_csv(raw)


def test_invalid_cells_and_literal_identifiers():
    frame, findings = load_csv(
        b"experiment,metric,seed,value,pair_id\na,m,0,1,001\na,m,-1,inf, 2\na,m,1,2,NA\n"
    )
    assert frame["pair_id"].tolist() == ["001", "NA"]
    assert findings[0]["fields"] == ["seed", "value", "pair_id"]
    assert findings[0]["record"] == 3


@pytest.mark.parametrize("change", [
    {"schema_version": True},
    {"alpha": float("nan")},
    {"correction": []},
    {"expected_seeds": {"a": [True]}},
    {"bootstrap_iterations": 99},
    {"random_seed": -1},
])
def test_bad_design_fields(inputs, change):
    data = json.loads(inputs["design.json"])
    with pytest.raises(InputError):
        load_design(json.dumps(data | change).encode())


@pytest.mark.parametrize("field", ["design", "pair_key"])
def test_pairing_metadata_required(inputs, field):
    data = json.loads(inputs["design.json"])
    del data["comparisons"][0][field]
    with pytest.raises(InputError):
        load_design(json.dumps(data).encode())


def test_duplicate_json_keys():
    with pytest.raises(InputError, match="Duplicate JSON key"):
        load_design(b'{"alpha": 0.1, "alpha": 0.05}')
