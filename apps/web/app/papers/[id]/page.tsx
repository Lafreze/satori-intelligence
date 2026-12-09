import Link from "next/link";
import { notFound } from "next/navigation";
import { ArrowLeft, ArrowUpRight } from "lucide-react";
import { read, date, subject, type Paper } from "@/lib/api";
import { buttonVariants } from "@/components/ui/button";
export const metadata = { title: "Paper record" };
export default async function PaperDetail({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  if (!/^\d{1,10}$/.test(id)) notFound();
  const paper = await read<Paper>("documents/" + id);
  return (
    <article className="detail">
      <Link href="/papers" className="text-link">
        <ArrowLeft size={15} /> Paper index
      </Link>
      <div className="eyebrow">
        arXiv · {paper.external_id}v{paper.version}
      </div>
      <h1>{paper.title}</h1>
      <p className="authors">{paper.authors.join(", ")}</p>
      <div className="topic-list">
        {paper.topics.map((t) => (
          <span className="tag" key={t}>
            {t}
          </span>
        ))}
      </div>
      <a
        className={buttonVariants()}
        href={paper.canonical_url}
        target="_blank"
        rel="noreferrer"
      >
        Open original on arXiv <ArrowUpRight size={14} />
      </a>
      <section className="panel article-body">
        <h2>Author abstract</h2>
        <p>{paper.abstract}</p>
      </section>
      <section className="panel article-body">
        <h2>Source record</h2>
        <dl>
          {[
            ["Primary category", subject(paper.primary_topic)],
            ["Published", date(paper.published_at)],
            ["Source updated", date(paper.updated_at)],
            ["Indexed", date(paper.ingested_at)],
            ["Ingestion run", String(paper.run_id)],
            ["Schema version", String(paper.schema_version)],
          ].map(([k, v]) => (
            <div key={k}>
              <dt>{k}</dt>
              <dd>{v}</dd>
            </div>
          ))}
        </dl>
      </section>
    </article>
  );
}
