"""Pinned, CPU-only local encoder and revision-aware indexing."""

import argparse
import hashlib
import os
from functools import cache
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import TYPE_CHECKING

import httpx
import sqlalchemy as sa

if TYPE_CHECKING:
    from model2vec import StaticModel
from sqlalchemy.dialects.postgresql import insert

from satori import db

REPO = "minishlab/potion-base-8M"
REVISION = "bf8b056651a2c21b8d2565580b8569da283cab23"
MODEL = f"{REPO}@{REVISION}:title-abstract-v1"
FILES = {
    "config.json": "2a6ac0e9aaa356a68a5688070db78fc3a464fefe85d2f06a1905ce3718687553",
    "model.safetensors": "f65d0f325faadc1e121c319e2faa41170d3fa07d8c89abd48ca5358d9a223de2",
    "tokenizer.json": "e67e803f624fb4d67dea1c730d06e1067e1b14d830e2c2202569e3ef0f70bb50",
    "modules.json": "a68dcbed0429dcdd5bfdca92b0b03cc30d09122c0a3fcf4758787d4b244e45b2",
}


def directory() -> Path:
    return Path(
        os.getenv("SATORI_MODEL_DIR", str(Path.home() / ".cache" / "satori" / REVISION))
    )


def digest_of(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def prepare() -> None:
    folder = directory()
    folder.mkdir(parents=True, exist_ok=True)
    for name, digest in FILES.items():
        target = folder / name
        if target.is_file() and digest_of(target) == digest:
            continue
        with NamedTemporaryFile(dir=folder, delete=False) as stream:
            temp = Path(stream.name)
        try:
            with (
                httpx.stream(
                    "GET",
                    f"https://huggingface.co/{REPO}/resolve/{REVISION}/{name}",
                    follow_redirects=True,
                    timeout=90,
                ) as response,
                temp.open("wb") as file,
            ):
                response.raise_for_status()
                for chunk in response.iter_bytes():
                    file.write(chunk)
            if digest_of(temp) != digest:
                raise ValueError(f"Invalid checksum for {name}")
            temp.chmod(0o644)
            temp.replace(target)
        finally:
            temp.unlink(missing_ok=True)


@cache
def encoder() -> "StaticModel":
    from model2vec import StaticModel

    path = directory()
    if not all((path / name).is_file() for name in FILES):
        raise RuntimeError(
            "Prepare the local encoder with python -m satori.embeddings --prepare"
        )
    if any(digest_of(path / name) != digest for name, digest in FILES.items()):
        raise RuntimeError(
            "Encoder checksum mismatch. Re-run python -m satori.embeddings --prepare."
        )
    return StaticModel.from_pretrained(str(path.resolve()))


def index_batch(engine: sa.Engine, size: int = 256) -> int:
    d, e = db.documents.c, db.embeddings.c
    with engine.begin() as conn:
        rows = conn.execute(
            sa.select(d.id, d.run_id, d.title, d.abstract)
            .select_from(db.documents.outerjoin(db.embeddings, e.document_id == d.id))
            .where(
                sa.or_(e.document_id.is_(None), e.run_id != d.run_id, e.model != MODEL)
            )
            .order_by(d.id)
            .limit(size)
            .with_for_update(of=db.documents, skip_locked=True)
        ).all()
        if not rows:
            return 0
        vectors = encoder().encode([r.title + " " + r.abstract for r in rows])
        records = [
            {"document_id": r.id, "run_id": r.run_id, "model": MODEL, "embedding": v}
            for r, v in zip(rows, vectors, strict=True)
        ]
        stmt = insert(db.embeddings)
        conn.execute(
            stmt.on_conflict_do_update(
                index_elements=[e.document_id],
                set_={k: stmt.excluded[k] for k in ("embedding", "model", "run_id")},
            ),
            records,
        )
    return len(rows)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--prepare", action="store_true", help="Download and verify encoder files only"
    )
    args = parser.parse_args()
    if args.prepare:
        prepare()
        return
    total = 0
    while count := index_batch(db.engine()):
        total += count
    print(f"Indexed {total} changed documents with {MODEL}", flush=True)


if __name__ == "__main__":
    main()
