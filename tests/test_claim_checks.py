from copy import deepcopy
from types import SimpleNamespace
from uuid import uuid4

from fastapi.testclient import TestClient

from satori import experiments
from satori.api import app
from satori.claim_checks import ComparisonScope, audit_comparison, excerpts_verdict
from satori.research import work_one

LEFT, RIGHT = "2405.04434v1", "2412.19437v1"
OPTIONS = dict(left=LEFT, right=RIGHT, lb="DeepSeek 67B", rb="DeepSeek-V2 Base")
CLAIM = dict(
    dataset="MMLU",
    side="left",
    value="99.9",
    baseline="Other",
    condition="hardware",
    expected="A100",
)


def test_saved_report_keeps_verdicts_and_source_cells(database, monkeypatch):
    samples = experiments.bundled_samples()
    monkeypatch.setattr(
        experiments, "paper", lambda version, full=False: samples[version]
    )
    client = TestClient(app)
    payload = dict(
        question="Verify these experimental scores",
        request_key=str(uuid4()),
        comparison={**OPTIONS, "assertion": CLAIM},
    )
    pid = client.post("/api/v1/research", json=payload).json()["id"]
    assert client.post("/api/v1/research", json=payload).json()["id"] == pid
    assert work_one(database)
    path = f"/api/v1/research/{pid}/report"
    saved = client.get(path).json()
    audit = saved["comparison"]
    assert audit["left"]["original_sha256"] == samples[LEFT]["sha256"]
    checks = audit["assertion"]["checks"]
    assert [(c["reported"], c["status"]) for c in checks] == [
        ("78.5", "Conflict"),
        ("DeepSeek 67B", "Conflict"),
        ("", "Insufficient evidence"),
    ]
    assert checks[0]["source"]["url"].startswith("https://arxiv.org/html/" + LEFT + "#")
    row = next(r for r in audit["rows"] if r["dataset"] == "MMLU")
    assert row["left"][0]["verification"]["status"] == "Supported"
    assert ["different", "baseline"] in row["issues"]
    monkeypatch.setattr(
        experiments,
        "paper",
        lambda version, full=False: {"error": "unavailable", "version": version},
    )
    assert client.get(path).json() == saved


def test_original_conflict_and_unavailability(monkeypatch):
    samples = experiments.bundled_samples()
    original = deepcopy(samples[LEFT])
    source = next(
        m
        for m in original["tables"][0]["measurements"]
        if m["dataset"] == "MMLU" and m["value"] == "78.5"
    )
    source["value"] = "77.2"

    def paper(version, full=False):
        if full:
            return (
                original
                if version == LEFT
                else {"error": "unavailable", "version": version}
            )
        return samples[version]

    monkeypatch.setattr(experiments, "paper", paper)
    audit = audit_comparison(
        ComparisonScope(**OPTIONS, assertion={**CLAIM, "value": "77.2"})
    )
    row = next(r for r in audit["rows"] if r["dataset"] == "MMLU")
    assert row["left"][0]["verification"]["changes"] == [
        dict(field="value", expected="78.5", reported="77.2")
    ]
    assert row["right"][0]["verification"]["status"] == "Insufficient evidence"
    assert audit["assertion"]["checks"][0]["status"] == "Supported"
    missing = audit_comparison(ComparisonScope(**OPTIONS, lm="unknown"))
    assert missing["left"]["selection_error"] and all(
        not r["left"] for r in missing["rows"]
    )


def test_textual_finding_needs_an_entire_supported_claim():
    evidence = [SimpleNamespace(number=1, quote="Accuracy was 75.2. Errors persisted.")]

    def verdict(text):
        return excerpts_verdict(SimpleNamespace(text=text, citations=[1]), evidence)

    assert verdict("Accuracy was 75.2.")["status"] == "Supported"
    assert verdict("Accuracy was 85.2.")["status"] == "Conflict"
    assert verdict("Accuracy was always 75.2.")["status"] == "Insufficient evidence"
    assert verdict("Accuracy improved by 32%.")["details"] == ["32%"]


def test_model_score_claim_uses_attached_report_cells(monkeypatch):
    from satori.claim_checks import finding_verdict, table_passages

    samples = experiments.bundled_samples()
    monkeypatch.setattr(
        experiments, "paper", lambda version, full=False: samples[version]
    )
    audit = audit_comparison(ComparisonScope(**OPTIONS))

    passages = table_passages(audit, "MMLU", 0)

    def check(text):
        return finding_verdict(
            SimpleNamespace(text=text, citations=[2]), [], audit, passages
        )

    assert len(passages) == 2
    wrong_method = finding_verdict(
        SimpleNamespace(text="DeepSeek-V2 Base scored 78.5 on MMLU.", citations=[1]),
        [],
        audit,
        passages,
    )
    assert wrong_method["status"] == "Insufficient evidence" and wrong_method[
        "details"
    ] == ["DeepSeek-V2"]
    assert wrong_method["sources"] == [passages[0].url]
    supported = check("DeepSeek-V3 Base scored 87.1 on MMLU.")
    assert supported["status"] == "Supported" and "#S4" in supported["sources"][0]
    assert check("DeepSeek-V3 Base 在 MMLU 上的得分为 99.9。")["status"] == "Conflict"
    assert (
        check("DeepSeek-V3 Base は MMLU で 87.1 点を記録した。")["status"]
        == "Supported"
    )
    assert (
        check("DeepSeek-V3 Base scored 87.1 on MMLU and surpasses all competitors.")[
            "status"
        ]
        == "Insufficient evidence"
    )


def test_question_report_can_include_both_excerpts_and_experiments(
    database, monkeypatch
):
    from pathlib import Path

    from satori.ingestion import ingest

    sample = (Path(__file__).with_name("fixtures") / "synthetic.atom").read_bytes()
    ingest(database, "file:test", lambda: sample)
    monkeypatch.setattr(
        experiments,
        "paper",
        lambda version, full=False: experiments.bundled_samples()[version],
    )
    client = TestClient(app)
    pid = client.post(
        "/api/v1/research",
        json={
            "question": "memory retrieval",
            "comparison": OPTIONS,
            "include_context": True,
        },
    ).json()["id"]
    assert work_one(database)
    report = client.get(f"/api/v1/research/{pid}/report").json()
    assert report["evidence"] and report["comparison"]["rows"]


def test_synthesis_can_cite_verified_table_cells_without_indexed_abstracts(
    database, monkeypatch
):
    from satori import research
    from satori.reports import Finding, Synthesis

    monkeypatch.setattr(
        experiments,
        "paper",
        lambda version, full=False: experiments.bundled_samples()[version],
    )
    monkeypatch.setenv("RESEARCH_MODEL", "local-test")
    monkeypatch.setenv("RESEARCH_MODEL_URL", "http://test.invalid/v1")

    def summarize(question, evidence, language, budget):
        source = next(e for e in evidence if RIGHT in e.title and "on MMLU." in e.quote)
        return Synthesis(
            findings=[
                Finding(
                    text="DeepSeek-V3 Base scored 87.1 on MMLU.",
                    citations=[source.number],
                )
            ]
        ), {"completion_tokens": 16}

    monkeypatch.setattr(research, "synthesize", summarize)
    client = TestClient(app)
    p = client.post(
        "/api/v1/research",
        json={
            "question": "Compare MMLU.",
            "comparison": OPTIONS,
            "include_context": True,
            "synthesis": True,
        },
    ).json()
    assert work_one(database)
    report = client.get(f"/api/v1/research/{p['id']}/report").json()
    assert (
        not report["evidence"] and report["finding_checks"][0]["status"] == "Supported"
    )
    n = report["findings"][0]["citations"][0]
    assert (
        report["table_evidence"][n - 1]["url"]
        == report["finding_checks"][0]["sources"][0]
    )
