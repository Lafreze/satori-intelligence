import { formatDate } from "@/lib/locale";
import { getUI, getLocale } from "@/lib/ui";
import { isOwner } from "@/lib/access";
import { BookmarkEditor } from "@/components/bookmark";
import Link from "next/link";
import { redirect, notFound } from "next/navigation";
import { ArrowLeft, ArrowUpRight } from "lucide-react";
import {
  read,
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
  const tr = await getUI();
  const locale = await getLocale();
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
        <ArrowLeft size={15} /> {tr(index[1])}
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
        {tr("Open original on")} {sourceName[paper.source]}{" "}
        <ArrowUpRight size={14} />
      </a>
      {paper.abstract && (
        <section className="panel article-body">
          <h2>
            {paper.source === "arxiv"
              ? tr("Author abstract")
              : tr("Description")}
          </h2>
          <p>{paper.abstract}</p>
        </section>
      )}
      {paper.source === "github" && (
        <section className="panel article-body">
          <h2>{tr("Repository observations")}</h2>
          <p className="subnote">
            {String(paper.attributes.language ?? tr("Language unavailable"))}{" "}
            {tr("· License")}{" "}
            {String(paper.attributes.license ?? tr("unspecified"))} ·{" "}
            {paper.attributes.archived ? tr("Archived") : tr("Unarchived")}
          </p>
          <div className="observations">
            <table>
              <thead>
                <tr>
                  <th>{tr("Observed (UTC)")}</th>
                  <th>{tr("Stars")}</th>
                  <th>{tr("Forks")}</th>
                  <th>{tr("Open issues¹")}</th>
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
          <small>
            {tr("¹ GitHub includes open pull requests in this count.")}
          </small>
        </section>
      )}
      {(await isOwner()) && <BookmarkEditor item={paper} />}
      <section className="panel article-body">
        <h2>{tr("Source record")}</h2>
        <Link className="text-link" href={"/graph?document_id=" + id}>
          {tr("Explore record relationships")} ↗
        </Link>
        <dl>
          {[
            [tr("Primary category"), tr(subject(paper.primary_topic))],
            [tr("Published"), formatDate(paper.published_at, locale)],
            [tr("Source updated"), formatDate(paper.updated_at, locale)],
            [tr("Indexed"), formatDate(paper.ingested_at, locale)],
            [tr("Ingestion run"), String(paper.run_id)],
            [tr("Schema version"), String(paper.schema_version)],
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
