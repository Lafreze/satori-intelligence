"use client";
import { useState } from "react";
import Link from "next/link";
import {
  ArrowRight,
  ArrowUpRight,
  BookOpen,
  ChevronLeft,
  ChevronRight,
  FileText,
  FolderGit2,
  Layers3,
  Network,
  Tag,
  UserRound,
} from "lucide-react";
import { useUI } from "./language";
import { queryPath, type Graph } from "@/lib/insights";

const kinds: Record<string, string> = {
  arxiv: "Paper",
  rss: "Industry article",
  github: "Repository",
  technology: "Technology",
  category: "Category",
  author: "Author",
  publisher: "Publisher",
  work: "Scholarly work",
  owner: "Repository owner",
};
const relations: Record<string, string> = {
  CITES: "Cites",
  CITED_BY: "Cited by",
  MENTIONS: "Mentions",
  MENTIONED_IN: "Mentioned in",
  CLASSIFIED_AS: "Classified as",
  AUTHORED_BY: "Authored by",
  OWNED_BY: "Owned by",
  PUBLISHED_BY: "Published by",
};
const icons = {
  arxiv: BookOpen,
  rss: FileText,
  github: FolderGit2,
  technology: Network,
  category: Tag,
  author: UserRound,
  publisher: Layers3,
  owner: UserRound,
};
function Icon({ kind }: { kind: string }) {
  const I = icons[kind as keyof typeof icons] ?? Tag;
  return <I size={17} aria-hidden="true" />;
}
const perPage = 4;
export function GraphExplorer({
  data,
  days,
  period,
  source,
  page,
}: {
  data: Graph;
  days?: string;
  period: string;
  source?: string;
  page: number;
}) {
  const t = useUI(),
    [index, setIndex] = useState(0);
  const start = Math.floor(index / perPage) * perPage,
    group = data.edges.slice(start, start + perPage),
    edge = data.edges[index];
  const topicMode = data.focus.kind === "technology",
    offset = topicMode ? (page - 1) * perPage : 0;
  const turn = (n: number) =>
    queryPath("/graph", {
      topic: data.focus.topic,
      source,
      days,
      period,
      page: String(n),
    });
  const label = (kind: string, name: string) =>
    kind === "technology" ? t(name) : name;
  return (
    <section className="panel graph-panel">
      <div className="section-head">
        <h2>
          <Network size={19} />
          {t("Relationship explorer")}
        </h2>
        <span className="subnote">
          {days
            ? t(period === "previous" ? "Previous period" : "Current period") +
              " · " +
              days +
              " " +
              t("days")
            : t("All time")}
          {source
            ? " · " +
              { rss: t("Official blogs"), github: "GitHub", arxiv: "arXiv" }[
                source
              ]
            : ""}
        </span>
      </div>
      <div className="network-canvas">
        <div className="focus-node">
          <span className="node-kind">
            <Icon kind={data.focus.kind} />
            {t(kinds[data.focus.kind])}
          </span>
          <h3>{label(data.focus.kind, data.focus.label)}</h3>
        </div>
        {group.length > 0 ? (
          <>
            <svg
              viewBox="0 0 100 100"
              preserveAspectRatio="none"
              aria-hidden="true"
              className="network-lines"
            >
              {group.map((_, i) => {
                const y = ((i + 0.5) * 100) / group.length;
                return (
                  <path
                    key={i}
                    className={index === start + i ? "active" : ""}
                    d={`M0 50 C50 50 50 ${y} 100 ${y}`}
                  />
                );
              })}
            </svg>
            <div className="neighbor-list">
              {group.map((e, i) => (
                <button
                  type="button"
                  className="neighbor"
                  aria-pressed={start + i === index}
                  key={start + i}
                  onClick={() => setIndex(start + i)}
                >
                  <span className="node-kind">
                    <Icon kind={e.kind} />
                    {t(relations[e.relation])} · {t(kinds[e.kind])}
                  </span>
                  <strong>{label(e.kind, e.label)}</strong>
                </button>
              ))}
            </div>
          </>
        ) : (
          <p className="subnote no-edges">
            {t("No matching relationships in this scope.")}
          </p>
        )}
      </div>
      <div className="graph-pager">
        <span>
          {t("Relationships shown")} ·{" "}
          {data.edges.length ? offset + start + 1 : 0}–
          {offset + Math.min(start + perPage, data.edges.length)} /{" "}
          {data.total.toLocaleString()}
        </span>
        {topicMode && data.total > perPage && (
          <div>
            {page > 1 && (
              <Link
                prefetch={false}
                href={turn(page - 1)}
                aria-label={t("Previous relationships")}
              >
                <ChevronLeft size={16} />
              </Link>
            )}
            {offset + perPage < data.total && (
              <Link
                prefetch={false}
                href={turn(page + 1)}
                aria-label={t("Next relationships")}
              >
                <ChevronRight size={16} />
              </Link>
            )}
          </div>
        )}
        {data.edges.length > perPage && (
          <div>
            <button
              aria-label={t("Previous relationships")}
              disabled={!start}
              onClick={() => setIndex(start - perPage)}
            >
              <ChevronLeft size={16} />
            </button>
            <button
              aria-label={t("Next relationships")}
              disabled={start + perPage >= data.edges.length}
              onClick={() => setIndex(start + perPage)}
            >
              <ChevronRight size={16} />
            </button>
          </div>
        )}
      </div>
      {edge && (
        <section className="edge-proof" aria-live="polite">
          <span className="node-kind">
            <FileText size={15} />
            {t("Relationship evidence")} ·{" "}
            {t(
              edge.field === "authors"
                ? "Attribution"
                : edge.field === "topics"
                  ? "Category"
                  : edge.field,
            )}
          </span>
          <blockquote>{edge.quote}</blockquote>
          <p className="subnote">{edge.record.title}</p>
          <div className="evidence-links">
            <Link
              href={
                "/graph?" +
                (edge.topic
                  ? "topic=" + edge.topic
                  : "document_id=" + (edge.target_document ?? edge.record.id))
              }
              hidden={
                !edge.target_document &&
                !edge.topic &&
                data.focus.kind !== "technology"
              }
            >
              {t("Explore this node")} <ArrowRight size={14} />
            </Link>
            <Link
              href={
                (edge.record.source === "arxiv" ? "/papers/" : "/documents/") +
                edge.record.id
              }
            >
              {t("View record")} <ArrowRight size={14} />
            </Link>
            {edge.target && (
              <a href={edge.target} target="_blank" rel="noreferrer">
                {t("Open linked work")} ↗
              </a>
            )}
            <a
              href={edge.evidence_url ?? edge.record.url}
              target="_blank"
              rel="noreferrer"
            >
              {t("Original source")} <ArrowUpRight size={14} />
            </a>
          </div>
          <details>
            <summary>{t("Evidence provenance")}</summary>
            <p>
              {edge.evidence_date ? (
                "OpenAlex · " + edge.evidence_date.slice(0, 10)
              ) : (
                <>
                  {t("Revision")} {edge.record.version} · {t("Collection run")}{" "}
                  #{edge.record.run_id}
                </>
              )}
            </p>
            <code>
              SHA-256 · {edge.evidence_checksum ?? edge.record.checksum}
            </code>
          </details>
        </section>
      )}
    </section>
  );
}
