"""Short-lived HTML parser. Keep database clients and API imports out of this process."""

import hashlib
import json
import re
import sys

from bs4 import BeautifulSoup, SoupStrainer

NUMBER = re.compile(r"[+−-]?\d+(?:\.\d+)?(?:\s*(?:±|\+/-)\s*\d+(?:\.\d+)?)?\s*%?")
METRIC_HEADER = re.compile(
    r"(accuracy|acc\.?|f1|macro[- ]f1|micro[- ]f1|exact match|em|bleu|rouge-[1-9l]|pass@\d+|recall@\d+|mr[r]?|ndcg@\d+|wer|perplexity)(?:\s*\((%)\))?",
    re.I,
)
MISSING = {"", "-", "—", "–", "n/a", "N/A"}
FIELDS = {
    "dataset": {
        "benchmark",
        "benchmark (metric)",
        "dataset",
        "data set",
        "dataset (metric)",
    },
    "metric": {"metric", "measure"},
    "method": {"model", "method", "system", "approach"},
    "score": {"score", "value", "result"},
    "baseline": {"baseline", "baseline model", "baseline method"},
    "base_score": {"baseline score", "baseline value", "baseline result"},
    "split": {"split", "test split", "dataset split"},
    "unit": {"unit", "units"},
    "protocol": {
        "protocol",
        "evaluation protocol",
        "evaluation setup",
        "experimental conditions",
        "conditions",
    },
    "shots": {"# shots", "#shots", "shots", "n-shot"},
    "version": {"dataset version", "benchmark version"},
    "hardware": {"hardware", "device", "gpu"},
    "temperature": {"temperature", "temp."},
    "seed": {"seed", "random seed"},
    "samples": {"samples", "# samples", "sample size", "n"},
    "size": {"size", "model size", "parameters", "# params"},
    "configuration": {"configuration", "setting", "setup"},
}


def compact(tag):
    return " ".join(tag.get_text(" ", strip=True).split())


def grid(table, anchor):
    """Expand merged cells while retaining the physical cell and table coordinates."""
    slots = {}
    rows = [r for r in table.find_all("tr") if r.find_parent("table") is table]
    if not rows or len(rows) > 300:
        return []
    for i, tr in enumerate(rows):
        col = 0
        for cell in tr.find_all(["th", "td"], recursive=False):
            while (i, col) in slots:
                col += 1
            height = int(cell.get("rowspan", 1))
            width = int(cell.get("colspan", 1))
            if not (1 <= height <= len(rows) - i and 1 <= width <= 64 - col):
                return []
            item = dict(
                text=compact(cell),
                anchor=cell.get("id") or anchor,
                row=i + 1,
                col=col + 1,
            )
            for y in range(i, i + height):
                for x in range(col, col + width):
                    if (y, x) in slots:
                        return []
                    slots[y, x] = item
            col += width
    width = max((x for _, x in slots), default=-1) + 1
    if not width or any(
        (y, x) not in slots for y in range(len(rows)) for x in range(width)
    ):
        return []
    return [[slots[y, x] for x in range(width)] for y in range(len(rows))]


def fields(headers):
    return {
        name: i
        for i, h in enumerate(headers)
        for name, labels in FIELDS.items()
        if h.casefold() in labels
    }


def parse_table(fig):
    tab = fig.find("table")
    anchor = fig.get("id")
    if not anchor or not tab or tab.find("table"):
        return None
    rows = grid(tab, anchor)
    if len(rows) < 2:
        return None
    first = rows[0]
    ix = fields([c["text"] for c in first])
    # A spanning axis identifies the depth of a multi-line header.
    axis = ix.get("dataset", ix.get("method"))
    if axis is None:
        return None
    depth = next(
        (i for i, r in enumerate(rows[1:], 1) if r[axis] is not first[axis]), len(rows)
    )
    headers = [
        " ".join(dict.fromkeys(r[i]["text"] for r in rows[:depth] if r[i]["text"]))
        for i in range(len(first))
    ]
    ix = fields(headers)
    caption = fig.find("figcaption")
    caption_text = compact(caption) if caption else ""
    measurements = []
    for row in rows[depth:]:
        metric_columns = {}
        if "dataset" in ix:
            dataset_cell = row[ix["dataset"]]
            entries = [
                (headers[i], dataset_cell, c)
                for i, c in enumerate(row)
                if headers[i] and i not in ix.values()
            ]
            if "score" in ix and "method" in ix:
                entries = [(row[ix["method"]]["text"], dataset_cell, row[ix["score"]])]
                if "baseline" in ix and "base_score" in ix:
                    entries.append(
                        (
                            row[ix["baseline"]]["text"],
                            dataset_cell,
                            row[ix["base_score"]],
                        )
                    )
            elif "method" in ix:
                metric_columns = {
                    i: m
                    for i, h in enumerate(headers)
                    if (m := METRIC_HEADER.fullmatch(h))
                }
                entries = [
                    (row[ix["method"]]["text"], dataset_cell, row[i])
                    for i in metric_columns
                ]
        else:
            method = row[ix["method"]]["text"]
            if "size" in ix:
                method += " " + row[ix["size"]]["text"]
            # Only recognize benchmark columns with explicit metric labels or well-known dataset names.
            entries = [
                (method, dict(first[i], text=h), row[i])
                for i, h in enumerate(headers)
                if i not in ix.values()
                and (
                    re.search(r"\((?:Acc\.?|EM|F1|BLEU|Pass@\d+|Accuracy)\)", h, re.I)
                    or re.fullmatch(
                        r"MMLU(?:-Pro)?|GSM8K|BBH|MATH|HumanEval|MBPP|HellaSwag|ARC-[CE]|WinoGrande",
                        h,
                        re.I,
                    )
                )
            ]
        for method, label, value in entries:
            if not method or not NUMBER.fullmatch(value["text"]):
                continue
            name = label["text"]
            if (
                not name
                or name.startswith("#")
                or name.lower() in {"architecture", "context length", "training tokens"}
            ):
                continue
            match = re.fullmatch(r"(.+?)\s*\(([^()]+)\)", name)
            metric = row[ix["metric"]]["text"] if "metric" in ix else ""
            if match and (
                "metric" in headers[axis].lower()
                or re.fullmatch(
                    r"Acc\.?|EM|F1|BPB|BLEU|Pass@\d+|Accuracy", match[2], re.I
                )
            ):
                name = match[1].strip()
                metric = metric or match[2]
            metric_header = metric_columns.get(value["col"] - 1)
            if metric_header:
                metric = metric_header[1]
            cond = {
                k: row[ix[k]]["text"]
                for k in (
                    "shots",
                    "split",
                    "protocol",
                    "configuration",
                    "version",
                    "seed",
                    "hardware",
                    "temperature",
                    "samples",
                )
                if k in ix and row[ix[k]]["text"] not in MISSING
            }
            if "score" in ix and "method" in ix:
                for i, heading in enumerate(headers):
                    if (
                        heading
                        and i not in ix.values()
                        and row[i]["text"] not in MISSING
                    ):
                        cond[heading] = row[i]["text"]
            unit = (
                row[ix["unit"]]["text"]
                if "unit" in ix
                else ("%" if value["text"].endswith("%") else "")
            )
            if metric_header and metric_header[2]:
                unit = metric_header[2]
            condition_anchors = {
                k: row[ix[k]]["anchor"] if k in ix else row[headers.index(k)]["anchor"]
                for k in cond
            }
            measurements.append(
                dict(
                    dataset=name,
                    metric=metric if metric not in MISSING else "",
                    method=method,
                    value=value["text"],
                    unit=unit if unit not in MISSING else "",
                    paired_reference=row[ix["baseline"]]["text"]
                    if "baseline" in ix
                    and "method" in ix
                    and method == row[ix["method"]]["text"]
                    else "",
                    conditions=cond,
                    condition_anchors=condition_anchors,
                    anchor=value["anchor"],
                    row=value["row"],
                    col=value["col"],
                    label=label["text"],
                )
            )
    if not measurements:
        return None
    return dict(anchor=anchor, caption=caption_text[:500], measurements=measurements)


def parse(body, version):
    soup = BeautifulSoup(
        body,
        "html.parser",
        from_encoding="utf-8",
        parse_only=SoupStrainer(["title", "figure"]),
    )
    tables = []
    for fig in soup.select("figure.ltx_table")[:100]:
        try:
            table = parse_table(fig)
        except (ValueError, TypeError):
            continue
        if table:
            tables.append(table)
    return dict(
        version=version,
        title=compact(soup.title) if soup.title else version,
        url="https://arxiv.org/html/" + version,
        sha256=hashlib.sha256(body).hexdigest(),
        tables=tables,
    )


if __name__ == "__main__":
    paper = parse(sys.stdin.buffer.read(), sys.argv[1])
    sys.stdout.buffer.write(
        json.dumps(paper, ensure_ascii=False, separators=(",", ":")).encode()
    )
