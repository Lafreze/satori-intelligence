import Link from "next/link";
import { ArrowRight, ArrowUpRight, FileText, ScanLine } from "lucide-react";
import { date, type Paper, subject } from "@/lib/api";

export function PaperList({ papers }: { papers: Paper[] }) {
  return (
    <div className="paper-list">
      {papers.map((paper) => (
        <article className="paper-row" key={paper.id}>
          <span className="paper-icon">
            <FileText size={19} strokeWidth={1.5} />
          </span>
          <div className="paper-copy">
            <div className="meta">
              <span className="tag">{paper.primary_topic}</span>
              <span>arXiv</span>
              <i /> <time>{date(paper.updated_at)}</time>
            </div>
            <h3>
              <Link href={"/papers/" + paper.id}>{paper.title}</Link>
            </h3>
            <p>{paper.abstract}</p>
          </div>
          <ArrowUpRight className="paper-arrow" size={15} />
        </article>
      ))}
    </div>
  );
}
export function Empty({ filtered = false }: { filtered?: boolean }) {
  return (
    <div className="empty">
      <ScanLine size={27} />
      <h3>{filtered ? "No matching papers" : "Awaiting the first papers"}</h3>
      <p>
        {filtered
          ? "Try another keyword or subject."
          : "Papers appear here after the worker imports source metadata."}
      </p>
      <Link href={filtered ? "/papers" : "/activity"} className="text-link">
        {filtered ? "Clear filters" : "View ingestion runs"}{" "}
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
            href={"/papers?topic=" + encodeURIComponent(name)}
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
