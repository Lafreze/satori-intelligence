"""Evaluate source-specific assertions and freeze both the evidence and the verdict."""

import re
from decimal import Decimal, InvalidOperation
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from satori import experiments
from satori.reports import TablePassage

Short = Annotated[str, Field(max_length=200)]
Revision = Annotated[
    str, Field(pattern=f"^{experiments.VERSION.pattern}$", max_length=60)
]
NUM = re.compile(r"(?<![\w.])[+−-]?\d+(?:\.\d+)?%?(?!\w|\.\d)")


class Assertion(BaseModel):
    model_config = ConfigDict(extra="forbid")
    dataset: Annotated[str, Field(min_length=1, max_length=200)]
    side: Literal["left", "right"]
    value: Short = ""
    metric: Short = ""
    baseline: Short = ""
    baseline_value: Short = ""
    condition: Short = ""
    expected: Short = ""

    @model_validator(mode="after")
    def meaningful(self):
        if bool(self.condition) != bool(self.expected) or not any(
            (self.value, self.metric, self.baseline, self.baseline_value, self.expected)
        ):
            raise ValueError("An assertion requires an expected field value")
        return self


class ComparisonScope(BaseModel):
    model_config = ConfigDict(extra="forbid")
    left: Revision
    right: Revision
    lt: Short = ""
    rt: Short = ""
    lm: Short = ""
    rm: Short = ""
    lb: Short | None = None
    rb: Short | None = None
    full: bool = False
    assertion: Assertion | None = None

    @model_validator(mode="after")
    def distinct(self):
        if self.left.rsplit("v", 1)[0] == self.right.rsplit("v", 1)[0]:
            raise ValueError("Choose distinct papers")
        return self


def canonical(text):
    return " ".join(text.split()).strip()


def excerpts_verdict(finding, evidence):
    cited = [e for e in evidence if e.number in finding.citations]
    claim = canonical(finding.text)
    # Only attest an entire quoted passage or a full sentence, never a shared fragment.
    exact = False
    conflicting = []
    claim_numbers = NUM.findall(claim)
    for e in cited:
        quote = canonical(e.quote)
        sentences = [quote, *re.split(r"(?<=[.!?。！？])\s+", quote)]
        for sentence in set(sentences):
            if claim == sentence:
                exact = True
            elif (
                claim_numbers
                and NUM.sub("§", claim) == NUM.sub("§", sentence)
                and claim_numbers != NUM.findall(sentence)
            ):
                conflicting.append(sentence)
    if conflicting:
        return dict(
            status="Conflict",
            reason="The cited sentence reports different numbers.",
            details=sorted(set(conflicting)),
        )
    if exact and len({e.number for e in cited}) == len(set(finding.citations)):
        return dict(
            status="Supported",
            reason="The complete statement is present in the cited passage.",
            details=[],
        )
    missing = [
        v for v in claim_numbers if all(v not in NUM.findall(e.quote) for e in cited)
    ]
    return dict(
        status="Insufficient evidence",
        reason="These numbers are absent from the cited passages."
        if missing
        else "The cited text does not establish the complete statement automatically.",
        details=missing,
    )


def source_ref(side, m, field="value"):
    anchor = (m.get("condition_anchors") or {}).get(field) or m["anchor"]
    coordinates = {"row": m["row"], "col": m["col"]} if anchor == m["anchor"] else {}
    return dict(
        **coordinates,
        url=side["paper"]["url"] + "#" + anchor,
        version=side["paper"]["version"],
        sha256=side.get("original_sha256") or side["paper"]["sha256"],
        table=side["selected"],
        method=m["method"],
        dataset=m["dataset"],
        metric=m["metric"],
        unit=m["unit"],
        value=m["value"],
        conditions=m["conditions"],
    )


def same_value(a, b):
    # Normalize decimal notation only, never silently convert scales or strip uncertainty.
    try:
        if a.endswith("%") != b.endswith("%"):
            return False
        return Decimal(a.removesuffix("%")) == Decimal(b.removesuffix("%"))
    except InvalidOperation:
        return canonical(a) == canonical(b)


def verify_assertion(claim, comparison):
    side = comparison[claim.side]
    candidates = [
        m
        for row in comparison["rows"]
        if row["dataset"].casefold() == claim.dataset.casefold()
        for m in row[claim.side]
    ]
    checks = []
    if len(candidates) != 1:
        return dict(
            claim=claim.model_dump(),
            status="Insufficient evidence",
            checks=[],
            reason="The selected table has no unique matching result.",
            sources=[
                side["paper"].get("url")
                or "https://arxiv.org/abs/" + side["paper"]["version"]
            ],
        )
    m = candidates[0]
    baseline = m.get("baseline")
    # A reader-selected reference is evidence of its reported score, not an author-declared baseline.
    for field, expected, actual, cell in [
        ("value", claim.value, m["value"], m),
        ("metric", claim.metric, m["metric"], m),
        (
            "baseline",
            claim.baseline,
            baseline["method"] if baseline else "",
            baseline or m,
        ),
        (
            "baseline_value",
            claim.baseline_value,
            baseline["value"] if baseline else "",
            baseline or m,
        ),
        (claim.condition, claim.expected, m["conditions"].get(claim.condition, ""), m),
    ]:
        if expected:
            original_field = {"baseline": "method", "baseline_value": "value"}.get(
                field, field
            )
            verification = cell["verification"]
            for change in verification["changes"]:
                if change["field"] == original_field:
                    actual = change["reported"]
            number = field in ("value", "baseline_value")
            unit = next(
                (
                    c["reported"]
                    for c in verification["changes"]
                    if c["field"] == "unit"
                ),
                cell["unit"],
            )
            check_value = (
                actual + "%"
                if number
                and unit == "%"
                and expected.endswith("%")
                and not actual.endswith("%")
                else actual
            )
            equal = (
                same_value(expected, check_value)
                if number
                else canonical(expected).casefold() == canonical(actual).casefold()
            )
            status = (
                "Insufficient evidence"
                if not actual
                else "Supported"
                if equal
                else "Conflict"
            )
            if (
                not side.get("original_sha256")
                or verification["reason"]
                == "The source cell could not be identified uniquely."
                or any(
                    c["field"] in ("dataset", "method") for c in verification["changes"]
                )
                or (
                    number
                    and expected.endswith("%")
                    and not unit
                    and not actual.endswith("%")
                )
            ):
                status = "Insufficient evidence"
            reason = (
                "Matched the versioned source table."
                if status == "Supported"
                else "The reported field differs from the claim."
                if status == "Conflict"
                else "The original table does not establish this field."
            )
            checks.append(
                dict(
                    field=field,
                    reason=reason,
                    expected=expected,
                    reported=actual,
                    status=status,
                    source=source_ref(side, cell, field),
                )
            )
    states = {c["status"] for c in checks}
    status = next(
        s for s in ("Conflict", "Insufficient evidence", "Supported") if s in states
    )
    return dict(claim=claim.model_dump(), status=status, checks=checks, sources=[])


# Only accept a single result statement. A matching number inside a broader claim
# cannot establish its implications, rank, causality, or evaluation conditions.
SCORE_STATEMENTS = tuple(
    re.compile(pattern, re.I)
    for pattern in (
        r"(?P<method>.+?) (?:scored|achieved a score of) (?P<value>[+−-]?\d+(?:\.\d+)?%?) on (?P<dataset>.+?)[.!]?",
        r"(?P<method>.+?)\s*在\s*(?P<dataset>.+?)\s*上(?:的得分为|得分为|获得了)\s*(?P<value>[+−-]?\d+(?:\.\d+)?%?)(?:\s*分)?[。.]?",
        r"(?P<method>.+?)\s*は\s*(?P<dataset>.+?)\s*で\s*(?P<value>[+−-]?\d+(?:\.\d+)?%?)\s*点を記録した[。.]?",
    )
)


def table_passages(comparison, question, offset):
    if not comparison:
        return []
    passages = []
    rows = comparison["rows"]
    focused = [
        r
        for r in rows
        if re.search(
            r"(?<![a-z0-9-])" + re.escape(r["dataset"]) + r"(?![a-z0-9-])",
            question,
            re.I,
        )
    ]
    for row in focused or rows:
        for key in ("left", "right"):
            if len(row[key]) != 1:
                continue
            m = row[key][0]
            if m["verification"]["status"] != "Supported":
                continue
            side = comparison[key]
            score = m["value"]
            if m["unit"] and not score.endswith(m["unit"]):
                score += m["unit"]
            quote = f"{m['method']} scored {score} on {m['dataset']}."
            if m["metric"]:
                quote += " Metric: " + m["metric"].rstrip(".") + "."
            if m["conditions"]:
                quote += (
                    " Conditions: "
                    + ", ".join(f"{k}={v}" for k, v in m["conditions"].items())
                    + "."
                )
            if row["issues"] or row["discrepancies"]:
                quote += " Direct comparability is unverified."
            passages.append(
                TablePassage(
                    method=m["method"],
                    dataset=m["dataset"],
                    row=m["row"],
                    col=m["col"],
                    number=offset + len(passages) + 1,
                    title=f"{side['paper']['version']} · {side['selected']}",
                    url=source_ref(side, m)["url"],
                    quote=quote[:900],
                )
            )
            if len(passages) == 8:
                return passages
    return passages


def finding_verdict(finding, evidence, comparison, table_evidence=()):
    passage = excerpts_verdict(finding, [*evidence, *table_evidence])
    if not comparison:
        return passage
    cited = [e for e in table_evidence if e.number in finding.citations]
    cited_urls = {e.url for e in cited}
    if cited_urls:
        passage["sources"] = sorted(cited_urls)
    claim = canonical(finding.text)
    match = next(
        (m for pattern in SCORE_STATEMENTS if (m := pattern.fullmatch(claim))), None
    )
    if not match:
        return passage
    dataset = match["dataset"].strip().casefold()
    method = match["method"].strip().casefold()
    cited_dataset = [e for e in cited if e.dataset.casefold() == dataset and e.method]
    if cited_dataset and not any(e.method.casefold() == method for e in cited_dataset):
        return dict(
            status="Insufficient evidence",
            reason="The cited cells name a different method. Method identity is unverified.",
            details=sorted({e.method for e in cited_dataset}),
            sources=sorted({e.url for e in cited_dataset}),
        )
    candidates = []
    for key in ("left", "right"):
        for row in comparison["rows"]:
            if row["dataset"].casefold() != dataset:
                continue
            for m in row[key]:
                for cell in (m, m.get("baseline")):
                    if cell and cell["method"].casefold() == method:
                        candidates.append((comparison[key], cell))
    if not candidates:
        return passage
    # Distinguish cells even when arXiv assigns only a table-level HTML anchor.
    cited_cells = {(e.url, e.row, e.col) for e in cited}
    specific = [
        (s, m)
        for s, m in candidates
        if (source_ref(s, m)["url"], m["row"], m["col"]) in cited_cells
    ]
    candidates = specific or candidates
    sources = list(dict.fromkeys(source_ref(s, m)["url"] for s, m in candidates))
    trusted = [
        cell for _, cell in candidates if cell["verification"]["status"] == "Supported"
    ]

    def agrees(cell):
        reported = cell["value"]
        if (
            match["value"].endswith("%")
            and cell["unit"] == "%"
            and not reported.endswith("%")
        ):
            reported += "%"
        return same_value(match["value"], reported)

    comparable = [
        c
        for c in trusted
        if not match["value"].endswith("%") or c["unit"] or c["value"].endswith("%")
    ]
    if any(not agrees(c) for c in comparable) or passage["status"] == "Conflict":
        return dict(
            status="Conflict",
            reason="Reported scores disagree with this claim.",
            details=list(dict.fromkeys(c["value"] for c in comparable))
            + passage["details"],
            sources=sources,
        )
    if len(candidates) == len(comparable) == 1 and (
        specific or passage["status"] == "Supported"
    ):
        return dict(
            status="Supported",
            reason="Matched the versioned source table.",
            details=[],
            sources=sources,
        )
    return dict(
        status="Insufficient evidence",
        reason="The finding does not cite the matching source cell."
        if len(candidates) == len(comparable) == 1
        else "The selected table has no unique matching result.",
        details=[],
        sources=sources,
    )


def verify_cells(side, records):
    original = experiments.paper(side["paper"]["version"], full=True)
    table = next(
        (t for t in original.get("tables", []) if t["anchor"] == side["selected"]), None
    )
    side["original_sha256"] = original.get("sha256")
    cells = {}
    for cell in table["measurements"] if table else []:
        cells.setdefault((cell["row"], cell["col"], cell["anchor"]), []).append(cell)
    for record in records:
        for m in (record, record.get("baseline")):
            if not m:
                continue
            matches = cells.get((m["row"], m["col"], m["anchor"]), [])
            if len(matches) != 1:
                reason = (
                    "The pinned HTML could not be read."
                    if "error" in original
                    else "The source cell could not be identified uniquely."
                )
                m["verification"] = dict(
                    status="Insufficient evidence", reason=reason, changes=[]
                )
                continue
            found = matches[0]
            fields = (
                "dataset",
                "method",
                "metric",
                "unit",
                "value",
                "paired_reference",
            )
            changes = [
                dict(field=k, expected=m.get(k, ""), reported=found.get(k, ""))
                for k in fields
                if m.get(k, "") != found.get(k, "")
            ]
            for k in sorted(m["conditions"].keys() | found["conditions"].keys()):
                a, b = m["conditions"].get(k, ""), found["conditions"].get(k, "")
                if a != b:
                    changes.append(dict(field=k, expected=a, reported=b))
            status = (
                "Conflict"
                if any(c["expected"] and c["reported"] for c in changes)
                else "Insufficient evidence"
                if changes
                else "Supported"
            )
            m["verification"] = dict(
                status=status,
                reason="Source fields differ from the saved selection."
                if changes
                else "Matched the versioned source table.",
                changes=changes,
            )


def audit_comparison(scope):
    data = experiments.compare(**scope.model_dump(exclude={"assertion"}))
    # Freeze the chosen table revision and rows. Do not substitute another method for an old selection.
    for key, prefix in (("left", "l"), ("right", "r")):
        side = data[key]
        requested = getattr(scope, key)
        side["paper"] = dict(side["paper"])
        side["paper"].setdefault("version", requested)
        side["paper"].setdefault("url", "https://arxiv.org/abs/" + requested)
        side["selection_error"] = any(
            getattr(scope, prefix + k) and getattr(scope, prefix + k) != side[f]
            for k, f in (("t", "selected"), ("m", "method"), ("b", "reference"))
        )
        if side["selection_error"]:
            for row in data["rows"]:
                row[key] = []
                row["issues"] = [["missing", "selection"]]
        for row in data["rows"]:
            for m in row[key]:
                if m.get("baseline"):
                    m["baseline"] = dict(m["baseline"])
        verify_cells(side, (m for row in data["rows"] for m in row[key]))
        side.pop("methods", None)
        side.pop("options", None)
    for row in data["rows"]:
        issues = row["issues"]
        left, right = data["left"], data["right"]
        if left["reference"] != right["reference"]:
            issues.append(
                [
                    "different"
                    if left["reference"] and right["reference"]
                    else "missing",
                    "baseline",
                ]
            )
        elif left["reference"] and any(
            not m.get("baseline") for k in ("left", "right") for m in row[k]
        ):
            issues.append(["missing", "baseline_value"])
        # A shared method can be a reference in either paper. Keep both observations.
        row["discrepancies"] = []
        for a in row["left"] if len(row["left"]) == len(row["right"]) == 1 else []:
            for b in row["right"]:
                for x in [a, a.get("baseline")]:
                    for y in [b, b.get("baseline")]:
                        if (
                            x
                            and y
                            and x["method"] == y["method"]
                            and x["metric"] == y["metric"]
                            and x["unit"] == y["unit"]
                            and not same_value(x["value"], y["value"])
                        ):
                            row["discrepancies"].append(
                                [source_ref(left, x), source_ref(right, y)]
                            )
        for key in ("left", "right"):
            for m in row[key]:
                for cell in (m, m.get("baseline")):
                    if cell and cell["verification"]["status"] != "Supported":
                        issue = [
                            "different"
                            if cell["verification"]["status"] == "Conflict"
                            else "missing",
                            "source verification",
                        ]
                        if issue not in issues:
                            issues.append(issue)
        row["verdict"] = (
            "Conflict"
            if any(i[0] == "different" for i in issues) or row["discrepancies"]
            else "Insufficient evidence"
            if issues
            else "Supported"
        )
    data["assertion"] = (
        verify_assertion(scope.assertion, data) if scope.assertion else None
    )
    return data
