import json
import re

from pydantic import BaseModel, Field

from satori.schemas import SourceDocument

SLUG = re.compile(r"[a-zA-Z0-9-]+/[a-zA-Z0-9_.-]+")


def repo_url(slug: str) -> str:
    if not SLUG.fullmatch(slug) or slug.split("/")[-1] in {".", ".."}:
        raise ValueError("Expected a GitHub owner/repository")
    return "https://api.github.com/repos/" + slug


class Owner(BaseModel):
    login: str


class License(BaseModel):
    spdx_id: str | None = None


class Repository(BaseModel):
    id: int = Field(gt=0)
    full_name: str
    private: bool
    owner: Owner
    description: str | None
    created_at: str
    updated_at: str
    pushed_at: str | None
    language: str | None
    topics: list[str] = Field(default_factory=list)
    license: License | None
    stargazers_count: int = Field(ge=0)
    forks_count: int = Field(ge=0)
    open_issues_count: int = Field(ge=0)
    archived: bool


def entries(payload: bytes) -> list[object]:
    return [json.loads(payload)]


def normalize(raw: object) -> SourceDocument:
    repo = Repository.model_validate(raw)
    repo_url(repo.full_name)
    if repo.private:
        raise ValueError("Only public repositories are supported")
    topic = repo.language or "Open source"
    return SourceDocument(
        source="github",
        type="repository",
        version=1,
        external_id=str(repo.id),
        title=repo.full_name,
        abstract=repo.description or "",
        authors=[repo.owner.login],
        primary_topic=topic,
        topics=list(dict.fromkeys([topic, *repo.topics])),
        canonical_url="https://github.com/" + repo.full_name,
        published_at=repo.created_at,
        updated_at=repo.updated_at,
        attributes={
            "language": repo.language,
            "license": repo.license.spdx_id if repo.license else None,
            "stars": repo.stargazers_count,
            "forks": repo.forks_count,
            "open_issues": repo.open_issues_count,
            "pushed_at": repo.pushed_at,
            "archived": repo.archived,
        },
    )
