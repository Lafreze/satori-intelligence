"""Explicit identifiers and attributable evidence for research artifacts."""

import re
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from urllib.parse import urlsplit

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import insert

from satori import db

# Reserve the low byte for extraction revisions so archived documents can be reprocessed.
DOCUMENT_PARSER_REVISION = 1


def document_stamp(run_id):
    return run_id * 256 + DOCUMENT_PARSER_REVISION


ARXIV = r"(?:\d{4}\.\d{4,5}|[a-z][a-zA-Z.-]+/\d{7})"
NAME = r"[A-Za-z0-9_-][A-Za-z0-9._-]{0,95}"
URL = re.compile(r"""https?://[^\s<>"'{}\\\[\]]+""", re.I)
PAPER_ID = re.compile(r"\barXiv:\s*(" + ARXIV + r")(?:v\d+)?\b", re.I)
CODE = re.compile(
    r"\b(?:our\s+)?(?:source code|code(?: and (?:data|models|weights))?|implementations?)\s+(?:(?:is|are|was|has been)\s+)?(?:(?:publicly|openly|now)\s+)?(?:available|released|published|open.sourced)(?:\s+(?:at|on|here|under))?\s*[:(\[]?\s*$|\bwe (?:release|released|publish|open.source) (?:our |the )?(?:source )?code(?: at| on)?\s*[:(\[]?\s*$",
    re.I,
)
NAMED_CODE = re.compile(
    r"^(?:(?:our|the)\s+)?(?:(?:evaluation|training|source|implementation)\s+)?code\s*[(\[]\s*$",
    re.I,
)
AVAILABLE_AFTER_LINK = re.compile(
    r"^[)\]\s]*(?:and (?:the |our )?(?:benchmark |training |evaluation )?(?:datasets?|models?|weights)"
    r"(?:\s*[(\[]https?://[^\s)\]]+[)\]])?\s+)?(?:is|are) (?:now |publicly |openly )?(?:available|released)\b",
    re.I,
)
REPRO = re.compile(
    r"\bwe\s+(?:(?:successfully|independently|partially)\s+)?(?:reproduced|replicated|could not reproduce|failed to reproduce|were unable to reproduce)\b",
    re.I,
)
OUTCOME = re.compile(
    r"\b(?:we (?:find|found|obtain|obtained|observe|observed)|our (?:results|experiments) (?:show|confirm)|achieved|relative error|accuracy)\b",
    re.I,
)


@dataclass(frozen=True)
class Node:
    url: str
    kind: str
    label: str


@dataclass(frozen=True)
class Edge:
    subject: Node
    relation: str
    target: Node
    locator: str
    quote: str


def paper_node(identifier):
    return Node("https://arxiv.org/abs/" + identifier, "paper", "arXiv:" + identifier)


def hub_node(kind, slug):
    if not isinstance(slug, str) or not re.fullmatch(NAME + "(?:/" + NAME + ")?", slug):
        return None
    if any(x.endswith(".") or ".." in x for x in slug.split("/")):
        return None
    return Node(
        "https://huggingface.co/" + ("datasets/" if kind == "dataset" else "") + slug,
        kind,
        slug,
    )


def linked_url(raw):
    try:
        parsed = urlsplit(raw.rstrip(".,;:!?)]}"))
    except ValueError:
        return None
    if parsed.scheme not in ("http", "https"):
        return None
    host, path = parsed.netloc.lower(), parsed.path.strip("/")
    if host == "doi.org" and (
        m := re.fullmatch(r"10\.48550/arxiv\.(" + ARXIV + r")(?:v\d+)?", path, re.I)
    ):
        return paper_node(m[1])
    if host in ("arxiv.org", "www.arxiv.org"):
        m = re.fullmatch(r"(?:abs|pdf)/(" + ARXIV + r")(?:v\d+)?(?:\.pdf)?", path)
        return paper_node(m[1]) if m else None
    parts = path.split("/")
    if host in ("github.com", "www.github.com") and len(parts) >= 2:
        repo = parts[1].removesuffix(".git")
        if parts[0].lower() in {
            "orgs",
            "users",
            "topics",
            "features",
            "marketplace",
            "settings",
            "apps",
            "search",
            "collections",
            "sponsors",
        }:
            return None
        if (
            re.fullmatch(r"[a-zA-Z0-9-]+", parts[0])
            and re.fullmatch(NAME, repo)
            and ".." not in repo
        ):
            name = parts[0] + "/" + repo
            return Node("https://github.com/" + name.lower(), "repository", name)
    if host in ("huggingface.co", "hf.co"):
        if parts[0] == "datasets" and len(parts) >= 2:
            return hub_node("dataset", "/".join(parts[1:3]))
        if len(parts) >= 2 and parts[0] not in {
            "datasets",
            "spaces",
            "docs",
            "blog",
            "papers",
            "api",
            "collections",
            "models",
            "join",
            "settings",
            "organizations",
            "learn",
            "posts",
        }:
            return hub_node("model", "/".join(parts[:2]))
    return None


def sentences(text):
    return [
        v.strip()
        for v in re.split(r"(?<=[.!?])\s+(?=[A-Z(])|[\r\n]+", text)
        if v.strip()
    ]


def extract(source, text, field):
    result = []
    parts = sentences(text)
    for index, sentence in enumerate(parts):
        if len(sentence) > 8000:
            continue
        papers = {}
        for match in URL.finditer(sentence):
            target = linked_url(match[0])
            if not target or target.url == source.url:
                continue
            relation = {
                "repository": "Links to repository",
                "model": "Links to model",
                "dataset": "Links to dataset",
                "paper": "References paper",
            }[target.kind]
            if (
                source.kind == "paper"
                and target.kind == "repository"
                and (
                    CODE.search(sentence[: match.start()])
                    or (
                        NAMED_CODE.search(sentence[: match.start()])
                        and AVAILABLE_AFTER_LINK.search(sentence[match.end() :])
                    )
                )
                and not re.search(
                    r"\b(?:no|neither)\s+(?:source\s+)?code\b",
                    sentence[: match.start()],
                    re.I,
                )
            ):
                relation = "Code available at"
            result.append(Edge(source, relation, target, field, sentence))
            if target.kind == "paper":
                papers[target.url] = target
        for m in PAPER_ID.finditer(sentence):
            target = paper_node(m[1])
            if target.url != source.url:
                papers[target.url] = target
                result.append(Edge(source, "References paper", target, field, sentence))
        if len(papers) == 1 and (claim := REPRO.search(sentence)):
            target = next(iter(papers.values()))
            # The work must be named in the reproduction claim itself.
            if target.label.split(":", 1)[1] not in sentence[claim.end() :]:
                continue
            quote = sentence
            if index + 1 < len(parts) and OUTCOME.search(parts[index + 1]):
                quote += " " + parts[index + 1]
            result.append(Edge(source, "Reports reproduction of", target, field, quote))
    return result


def card_edges(source, data):
    card = data.get("cardData") or {}
    edges = []
    for tag in data.get("tags") or []:
        if isinstance(tag, str) and (m := PAPER_ID.fullmatch(tag)):
            edges.append(
                Edge(source, "Card references paper", paper_node(m[1]), "tags", tag)
            )
    for field, kind, relation in [
        ("datasets", "dataset", "Card lists dataset"),
        ("base_model", "model", "Based on model"),
    ]:
        values = card.get(field, [])
        for v in values if isinstance(values, list) else [values]:
            if (target := hub_node(kind, v)) and target.url != source.url:
                edges.append(Edge(source, relation, target, "cardData." + field, v))
    return edges


def save_node(conn, node, document_id=None):
    stmt = insert(db.artifact_nodes).values(
        url=node.url, kind=node.kind, label=node.label, document_id=document_id
    )
    if document_id is None:
        conn.execute(stmt.on_conflict_do_nothing())
    else:
        conn.execute(
            stmt.on_conflict_do_update(
                index_elements=["url"],
                set_={"label": node.label, "document_id": document_id},
            )
        )


def reconcile(
    conn,
    origin,
    stamp,
    checksum,
    url,
    revision,
    date,
    edges,
    owner=None,
    document_id=None,
):
    """Replace one source's current assertions only when accepting its new revision."""
    inputs, links = db.artifact_inputs, db.artifact_links
    stmt = insert(inputs).values(key=origin, stamp=stamp, checksum=checksum)
    accepted = conn.scalar(
        stmt.on_conflict_do_update(
            index_elements=["key"],
            set_={"stamp": stamp, "checksum": checksum},
            where=inputs.c.stamp < stamp,
        ).returning(inputs.c.key)
    )
    if accepted is None:
        return
    if owner:
        save_node(conn, owner, document_id)
    nodes = {n.url: n for edge in edges for n in [edge.subject, edge.target]}
    for key in sorted(nodes):
        if not owner or key != owner.url:
            save_node(conn, nodes[key])
    keep = []
    now = datetime.now(UTC)
    distinct = {}
    for e in edges:
        distinct.setdefault((e.subject.url, e.relation, e.target.url), e)
    for (subject, relation, target), e in distinct.items():
        values = dict(
            evidence_url=url,
            revision=revision,
            checksum=checksum,
            locator=e.locator,
            quote=e.quote,
            source_date=date,
        )
        stmt = insert(links).values(
            origin=origin,
            subject=subject,
            relation=relation,
            object=target,
            observed_at=now,
            **values,
        )
        update = values.copy()
        if origin.startswith(("readme:", "paper-page:")):
            update["source_date"] = sa.case(
                (links.c.quote == e.quote, links.c.source_date), else_=date
            )
        keep.append(
            conn.scalar(
                stmt.on_conflict_do_update(
                    constraint="uq_artifact_evidence", set_=update
                ).returning(links.c.id)
            )
        )
    conn.execute(
        links.delete().where(links.c.origin == origin, links.c.id.not_in(keep))
    )


def sync_document(conn, doc, document_id, run_id, checksum):
    if doc.source not in ("arxiv", "github", "rss"):
        return
    if doc.source == "rss" and not re.search(
        r"arxiv|github\.com|huggingface\.co/(?:datasets/|[^/ ]+/)", doc.abstract, re.I
    ):
        if not conn.scalar(
            sa.select(db.artifact_inputs.c.key).where(
                db.artifact_inputs.c.key == f"doc:{document_id}"
            )
        ):
            return
    node = (
        paper_node(doc.external_id)
        if doc.source == "arxiv"
        else linked_url(doc.canonical_url)
    )
    if doc.source == "rss":
        node = Node(doc.canonical_url, "article", doc.title)
    if not node:
        return
    node = replace(node, label=doc.title)
    edges = extract(
        node, doc.abstract, "abstract" if doc.source == "arxiv" else "description"
    )
    reconcile(
        conn,
        f"doc:{document_id}",
        document_stamp(run_id),
        checksum,
        doc.canonical_url,
        "v" + str(doc.version),
        doc.updated_at,
        edges,
        node,
        document_id,
    )


def sync_card(conn, node, data, checksum):
    date = datetime.fromisoformat(data["lastModified"])
    date = date.replace(tzinfo=UTC) if date.tzinfo is None else date
    pinned = (
        "https://huggingface.co/api/"
        + ("models/" if node.kind == "model" else "datasets/")
        + node.label
        + "/revision/"
        + data["sha"]
    )
    reconcile(
        conn,
        "card:" + node.url,
        int(date.timestamp() * 1_000_000),
        checksum,
        pinned,
        data["sha"],
        date,
        card_edges(node, data),
        node,
    )
