import hashlib

from fastapi.testclient import TestClient

from satori.api import app
from satori.experiments import assessment, choose, compare_records, parse


def source(values, fields=None):
    cols = fields or [
        "Dataset",
        "Metric",
        "Model",
        "Score",
        "Baseline",
        "Baseline score",
        "Unit",
        "Split",
        "Protocol",
        "Dataset version",
        "Temperature",
    ]
    rows = ["<tr>" + "".join(f"<th>{c}</th>" for c in cols) + "</tr>"]
    for i, row in enumerate(values):
        rows.append(
            "<tr>"
            + "".join(f"<td id='r{i}c{j}'>{c}</td>" for j, c in enumerate(row))
            + "</tr>"
        )
    return (
        "<title>Fixture</title><figure class='ltx_table' id='T1'><figcaption>Table 1</figcaption><table>"
        + "".join(rows)
        + "</table></figure>"
    ).encode()


def test_evidence_and_comparability():
    body = source(
        [
            [
                "Eval",
                "F1",
                "Model A",
                "91.0",
                "Old",
                "89.1",
                "%",
                "test",
                "greedy",
                "2024",
                "0",
            ]
        ]
    )
    p = parse(body, "2601.12345v1")
    record = choose(p, "T1", "Model A", "Old")["records"][0]
    assert p["sha256"] == hashlib.sha256(body).hexdigest()
    assert (record["value"], record["anchor"], record["row"], record["col"]) == (
        "91.0",
        "r0c3",
        2,
        4,
    )
    assert (
        record["baseline"]["anchor"] == "r0c5"
        and record["condition_anchors"]["temperature"] == "r0c10"
    )
    assert assessment(record, record) == []
    other = dict(
        record,
        conditions=record["conditions"] | {"split": "validation", "temperature": "1"},
    )
    assert ["different", "split"] in assessment(record, other)
    assert ["different", "temperature"] in assessment(record, other)
    assert ["different", "metric"] in assessment(record, dict(record, metric="Recall"))
    assert ["missing", "unit"] in assessment(record, dict(record, unit=""))
    assert compare_records([record], [])[0]["issues"] == [["unpaired", "dataset"]]
    assert compare_records([record, record], [record])[0]["issues"] == [
        ["ambiguous", "conditions"]
    ]


def test_explicit_metric_columns_and_missing_values():
    p = parse(
        source(
            [["X", "Ours", "80.5", "—"], ["X", "Other", "75", "82"]],
            ["Dataset", "Method", "Accuracy (%)", "F1"],
        ),
        "2601.12345v2",
    )
    m = choose(p, "T1", "Ours", "Other")["records"]
    assert (
        len(m) == 1
        and m[0]["metric"] == "Accuracy"
        and m[0]["unit"] == "%"
        and m[0]["baseline"]["value"] == "75"
    )


def test_public_comparison_uses_actual_versioned_cells():
    client = TestClient(app)
    path = "/api/v1/experiments/compare"
    args = {
        "left": "2405.04434v1",
        "right": "2412.19437v1",
        "lb": "DeepSeek 67B",
        "rb": "DeepSeek-V2 Base",
    }
    data = client.get(path, params=args).json()
    row = next(r for r in data["rows"] if r["dataset"] == "MMLU")
    assert row["left"][0]["method"] == "DeepSeek-V2"
    assert row["right"][0]["method"] == "DeepSeek-V3 Base"
    assert row["right"][0]["baseline"]["value"] == "78.4"
    assert row["right"][0]["anchor"].startswith("S4.T3.") and row["issues"]
    assert (
        client.get(path, params=args | {"right": "2405.04434v2"}).json()["error"]
        == "same"
    )
    assert (
        client.get(path, params=args | {"left": "https://example.test/"}).json()[
            "error"
        ]
        == "invalid"
    )
