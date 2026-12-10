import { formatDate } from "@/lib/locale";
import { getUI, getLocale } from "@/lib/ui";
import type { Ranking } from "@/lib/research";
import Link from "next/link";
import { ArrowRight, ArrowUpRight, FileText, ScanLine } from "lucide-react";
import { type Paper, subject, sourceName, recordPath } from "@/lib/api";

import { isOwner } from "@/lib/access";
export async function PaperList({
  papers,
  ranking,
}: {
  papers: Paper[];
  ranking?: Ranking;
}) {
  const tr = await getUI();
  const locale = await getLocale();
  const owner = await isOwner();
  return (
    <div className="paper-list">
      {papers.map((paper, index) => (
        <article className="paper-row" key={paper.id}>
          <span className="paper-icon">
            <FileText size={19} strokeWidth={1.5} />
          </span>
          <div className="paper-copy">
            <div className="meta">
              <span className="tag">{paper.primary_topic}</span>
              <span>{sourceName[paper.source]}</span>
              <i /> <time>{formatDate(paper.updated_at, locale)}</time>
            </div>
            <h3>
              <Link href={recordPath(paper)}>{paper.title}</Link>
            </h3>
            {paper.abstract && <p>{paper.abstract}</p>}
            {ranking && (
              <small className="subnote">
                {[
                  ranking.hits[index].lexical_rank &&
                    tr("Full text #") + ranking.hits[index].lexical_rank,
                  ranking.hits[index].semantic_rank &&
                    tr("Semantic #") + ranking.hits[index].semantic_rank,
                ]
                  .filter(Boolean)
                  .join(" · ")}
              </small>
            )}
            {owner && paper.saved && (
              <small className="subnote">
                {tr("Saved")}
                {paper.tags?.length ? " · " + paper.tags.join(", ") : ""}
              </small>
            )}
          </div>
          <ArrowUpRight className="paper-arrow" size={15} />
        </article>
      ))}
    </div>
  );
}
export async function Empty({
  filtered = false,
  path = "/papers",
}: {
  filtered?: boolean;
  path?: string;
}) {
  const tr = await getUI();
  const owner = await isOwner();
  return (
    <div className="empty">
      <ScanLine size={27} />
      <h3>
        {filtered
          ? path === "/papers"
            ? tr("No matching papers")
            : tr("No matching records")
          : path === "/knowledge"
            ? tr("Your collection is empty")
            : tr("Awaiting the first records")}
      </h3>
      <p>
        {filtered
          ? tr("Try another keyword or subject.")
          : path === "/knowledge"
            ? tr("Save a record from its detail page to keep it here.")
            : tr(
                "Records appear here after the worker imports source metadata.",
              )}
      </p>
      <Link
        href={
          filtered
            ? path
            : path === "/knowledge" || !owner
              ? "/search"
              : "/activity"
        }
        className="text-link"
      >
        {filtered
          ? tr("Clear filters")
          : path === "/knowledge"
            ? tr("Browse index")
            : owner
              ? tr("View ingestion runs")
              : tr("Browse index")}{" "}
        <ArrowRight size={14} />
      </Link>
    </div>
  );
}
export async function Coverage({
  topics,
  total,
}: {
  topics: { name: string; count: number }[];
  total: number;
}) {
  const tr = await getUI();
  return (
    <section className="panel coverage">
      <div className="section-head">
        <h2>{tr("Subject coverage")}</h2>
      </div>
      <p className="subnote">{tr("Primary categories in the index")}</p>
      <div className="bars">
        {topics.slice(0, 5).map(({ name, count }) => (
          <Link
            href={"/search?topic=" + encodeURIComponent(name)}
            key={name}
            title={tr(subject(name))}
          >
            <div>
              <span>{tr(subject(name))}</span>
              <b>{count}</b>
            </div>
            <div className="track">
              <span style={{ width: (100 * count) / total + "%" }} />
            </div>
          </Link>
        ))}
        {total === 0 && (
          <p className="subnote">{tr("No indexed categories yet.")}</p>
        )}
      </div>
    </section>
  );
}
