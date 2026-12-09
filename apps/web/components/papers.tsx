import type { Ranking } from "@/lib/research";
import Link from "next/link";
import { ArrowRight, ArrowUpRight, FileText, ScanLine } from "lucide-react";
import { date, type Paper, subject, sourceName, recordPath } from "@/lib/api";

export function PaperList({
  papers,
  ranking,
}: {
  papers: Paper[];
  ranking?: Ranking;
}) {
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
              <i /> <time>{date(paper.updated_at)}</time>
            </div>
            <h3>
              <Link href={recordPath(paper)}>{paper.title}</Link>
            </h3>
            {paper.abstract && <p>{paper.abstract}</p>}
            {ranking && (
              <small className="subnote">
                {[
                  ranking.hits[index].lexical_rank &&
                    "Full text #" + ranking.hits[index].lexical_rank,
                  ranking.hits[index].semantic_rank &&
                    "Semantic #" + ranking.hits[index].semantic_rank,
                ]
                  .filter(Boolean)
                  .join(" · ")}
              </small>
            )}
            {paper.saved && (
              <small className="subnote">
                Saved{paper.tags?.length ? " · " + paper.tags.join(", ") : ""}
              </small>
            )}
          </div>
          <ArrowUpRight className="paper-arrow" size={15} />
        </article>
      ))}
    </div>
  );
}
export function Empty({
  filtered = false,
  path = "/papers",
}: {
  filtered?: boolean;
  path?: string;
}) {
  return (
    <div className="empty">
      <ScanLine size={27} />
      <h3>
        {filtered
          ? path === "/papers"
            ? "No matching papers"
            : "No matching records"
          : path === "/knowledge"
            ? "Your collection is empty"
            : "Awaiting the first records"}
      </h3>
      <p>
        {filtered
          ? "Try another keyword or subject."
          : path === "/knowledge"
            ? "Save a record from its detail page to keep it here."
            : "Records appear here after the worker imports source metadata."}
      </p>
      <Link
        href={filtered ? path : path === "/knowledge" ? "/search" : "/activity"}
        className="text-link"
      >
        {filtered
          ? "Clear filters"
          : path === "/knowledge"
            ? "Browse index"
            : "View ingestion runs"}{" "}
        <ArrowRight size={14} />
      </Link>
    </div>
  );
}
export function Coverage({
  topics,
  total,
}: {
  topics: { name: string; count: number }[];
  total: number;
}) {
  return (
    <section className="panel coverage">
      <div className="section-head">
        <h2>Subject coverage</h2>
      </div>
      <p className="subnote">Primary categories in the index</p>
      <div className="bars">
        {topics.slice(0, 5).map(({ name, count }) => (
          <Link
            href={"/search?topic=" + encodeURIComponent(name)}
            key={name}
            title={subject(name)}
          >
            <div>
              <span>{subject(name)}</span>
              <b>{count}</b>
            </div>
            <div className="track">
              <span style={{ width: (100 * count) / total + "%" }} />
            </div>
          </Link>
        ))}
        {total === 0 && <p className="subnote">No indexed categories yet.</p>}
      </div>
    </section>
  );
}
