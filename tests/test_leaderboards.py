import httpx

from satori import leaderboards as boards


def test_separate_protocols_ties_and_release_links():
    sources = boards.bundled()
    assert set(sources) == {"MMMU", "MathVista", "EvalPlus"}
    assert len(sources["EvalPlus"]["boards"]) == 4
    for data in sources.values():
        assert data["revision"] in data["snapshot"]
        for board in data["boards"]:
            scores = [e["score"] for e in board["entries"]]
            assert scores == sorted(scores, reverse=True)
            assert len(scores) >= 5 and all(v == scores[4] for v in scores[5:])
    result = boards.ranking(
        "Example",
        "Test",
        "Accuracy",
        [(str(k), v, None) for k, v in enumerate([90, 85, 80, 75, 70, 70, 60])],
    )
    assert len(result["entries"]) == 6 and result["count"] == 7


def test_failed_refresh_preserves_last_good_revision(database, monkeypatch):
    first = boards.bundled()["MathVista"] | {"revision": "a" * 40}
    monkeypatch.setattr(
        boards,
        "fetch_source",
        lambda client, name, old: first if name == "MathVista" else old,
    )
    boards.refresh(database, None)

    def fail(*args):
        raise httpx.ReadError("offline")

    monkeypatch.setattr(boards, "fetch_source", fail)
    boards.refresh(database, None)
    assert boards.current(database)["MathVista"] == first
