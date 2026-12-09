from datetime import datetime
from typing import Annotated, Literal

from pydantic import AwareDatetime, BaseModel, Field, StringConstraints

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


Source = Literal["arxiv", "github", "rss"]


class SourceDocument(BaseModel):
    source: Source
    type: Literal["paper", "repository", "article"]
    attributes: dict[str, str | int | bool | None] = Field(default_factory=dict)
    external_id: Text
    version: int = Field(ge=1)
    title: Text
    abstract: str
    authors: list[Text] = Field(min_length=1)
    primary_topic: Text
    topics: list[Text] = Field(min_length=1)
    canonical_url: Text
    published_at: AwareDatetime
    updated_at: AwareDatetime


class Paper(SourceDocument):
    source: Literal["arxiv"] = "arxiv"
    type: Literal["paper"] = "paper"
    abstract: Text


class Document(SourceDocument):
    saved: bool = False
    note: str | None = None
    tags: list[str] | None = None
    id: int
    ingested_at: datetime
    run_id: int
    schema_version: int


class DocumentPage(BaseModel):
    items: list[Document]
    total: int
    page: int
    page_size: int


class Issue(BaseModel):
    stage: str
    message: str
    entry: int | None = None


class Run(BaseModel):
    id: int
    source: str
    request_url: str
    status: str
    started_at: datetime
    finished_at: datetime | None
    raw_sha256: str | None
    applied: int
    unchanged: int
    errors: list[Issue]


class Topic(BaseModel):
    name: str
    count: int


class Overview(BaseModel):
    sources: dict[str, int]
    total: int
    topics: list[Topic]
    latest_run: Run | None


class Bookmark(BaseModel):
    note: str = Field(max_length=12000)
    tags: list[
        Annotated[
            str, StringConstraints(strip_whitespace=True, min_length=1, max_length=64)
        ]
    ] = Field(max_length=20)


class Snapshot(BaseModel):
    observed_at: datetime
    run_id: int
    stars: int
    forks: int
    open_issues: int
