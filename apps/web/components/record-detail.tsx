import { BookmarkEditor } from "@/components/bookmark";
import Link from "next/link";
import { redirect, notFound } from "next/navigation";
import { ArrowLeft, ArrowUpRight } from "lucide-react";
import {
  read,
  date,
  subject,
  sourceName,
  type Paper,
  type Snapshot,
} from "@/lib/api";
import { buttonVariants } from "@/components/ui/button";

export async function RecordDetail({
  paperOnly = false,
  params,
}: {
  params: Promise<{ id: string }>;
  paperOnly?: boolean;
}) {
  const { id } = await params;
  if (!/^\d{1,10}$/.test(id)) notFound();
  const paper = await read<Paper>("documents/" + id);
  if (paperOnly && paper.source !== "arxiv") redirect("/documents/" + id);
  const index = {
    arxiv: ["/papers", "Paper index"],
    github: ["/repositories", "Repositories"],
    rss: ["/industry", "Industry updates"],
  }[paper.source];
  const history =
    paper.source === "github"
      ? await read<Snapshot[]>("repositories/" + id + "/snapshots")
      : [];
  return (
    <article className="detail">
      <Link href={index[0]} className="text-link">
        <ArrowLeft size={15} /> {index[1]}
      </Link>
      <div className="eyebrow">
        {sourceName[paper.source]} · {paper.external_id}
        {paper.type === "paper" && "v" + paper.version}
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
        Open original on {sourceName[paper.source]} <ArrowUpRight size={14} />
      </a>
      {paper.abstract && (
        <section className="panel article-body">
          <h2>
            {paper.source === "arxiv" ? "Author abstract" : "Description"}
          </h2>
          <p>{paper.abstract}</p>
        </section>
      )}
      {paper.source === "github" && (
        <section className="panel article-body">
          <h2>Repository observations</h2>
          <p className="subnote">
            {String(paper.attributes.language ?? "Language unavailable")} ·
            License {String(paper.attributes.license ?? "unspecified")} ·{" "}
            {paper.attributes.archived ? "Archived" : "Unarchived"}
          </p>
          <div className="observations">
            <table>
              <thead>
                <tr>
                  <th>Observed (UTC)</th>
                  <th>Stars</th>
                  <th>Forks</th>
                  <th>Open issues¹</th>
                </tr>
              </thead>
              <tbody>
                {history.map((row) => (
                  <tr key={row.run_id}>
                    <td>
                      {new Date(row.observed_at)
                        .toISOString()
                        .slice(0, 16)
                        .replace("T", " ")}
                    </td>
                    <td>{row.stars}</td>
                    <td>{row.forks}</td>
                    <td>{row.open_issues}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <small>¹ GitHub includes open pull requests in this count.</small>
        </section>
      )}
      <BookmarkEditor item={paper} />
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
