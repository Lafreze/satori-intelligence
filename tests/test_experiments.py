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


def test_isolated_parser_preserves_source_cells():
    from satori.experiments import parse_isolated

    body = source(
        [["X", "Ours", "80.5", "81"]], ["Dataset", "Method", "Accuracy (%)", "F1"]
    )
    body += b"<p>Outside</p><figure class='ltx_figure'>Unrelated figure</figure>"
    assert parse_isolated(body, "2601.12345v1") == parse(body, "2601.12345v1")


def test_cache_shared_across_workers_and_bounded(database, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor

    import sqlalchemy as sa

    from satori import db, experiments

    calls = []

    def fetch(version):
        calls.append(version)
        return {"version": version, "tables": [], "sha256": "a" * 64}

    monkeypatch.setattr(experiments, "fetch_paper", fetch)
    monkeypatch.setattr(experiments, "MAX_CACHED_PAPERS", 2)
    version = "2405.04434v1"
    assert experiments.paper(version)["tables"] and not calls
    with ThreadPoolExecutor(2) as pool:
        results = list(pool.map(experiments.paper, [version, version], [True, True]))
    assert results[0] == results[1] and calls == [version]
    database.dispose()
    assert experiments.paper(version, full=True) == results[0] and len(calls) == 1
    monkeypatch.setattr(experiments, "PARSER_VERSION", 2)
    experiments.paper(version, full=True)
    assert len(calls) == 2
    for other in ["2601.12345v1", "2601.12345v2"]:
        experiments.paper(other)
    with database.connect() as conn:
        assert set(conn.scalars(sa.select(db.experiment_cache.c.version))) == {
            "2601.12345v1",
            "2601.12345v2",
        }


def test_unavailable_paper_can_be_retried(database, monkeypatch):
    from satori import experiments

    def offline(version):
        raise experiments.SourceError("unavailable")

    version = "2405.44444v1"
    monkeypatch.setattr(experiments, "fetch_paper", offline)
    assert experiments.paper(version)["error"] == "unavailable"
    monkeypatch.setattr(
        experiments, "fetch_paper", lambda v: {"version": v, "tables": []}
    )
    assert experiments.paper(version) == {"version": version, "tables": []}
