import Link from "next/link";
import { notFound } from "next/navigation";
import { read, sourceName } from "@/lib/api";
import {
  terminal,
  type Project,
  type Report,
  type ResearchEvent,
} from "@/lib/research";
import { Progress } from "@/components/research-progress";
import { cancelResearch } from "../actions";
import { Button } from "@/components/ui/button";
export default async function Detail({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  if (!/^\d{1,10}$/.test(id)) notFound();
  const path = "research/" + id;
  const [project, events] = await Promise.all([
    read<Project>(path),
    read<ResearchEvent[]>(path + "/timeline"),
  ]);
  const report =
    project.has_report && terminal(project.status)
      ? await read<Report>(path + "/report")
      : null;
  const scope = project.settings;
  return (
    <article className="detail">
      <Link className="text-link" href="/research">
        ← Research projects
      </Link>
      <div className="eyebrow">Research project · {project.id}</div>
      <h1>{project.question}</h1>
      <div className="topic-list">
        <span className="tag">{project.status}</span>
        <span className="subnote">
          {scope.source ? sourceName[scope.source] : "All sources"} · up to{" "}
          {scope.max_sources} sources{scope.since && " · from " + scope.since}
          {scope.until && " · through " + scope.until}
        </span>
      </div>
      {terminal(project.status) ? (
        <Link className="text-link" href={"/research?from=" + id}>
          Run again with these settings →
        </Link>
      ) : (
        <form action={cancelResearch.bind(null, project.id)}>
          <Button variant="outline">Cancel project</Button>
        </form>
      )}
      {report && (
        <>
          <section className="panel article-body">
            <h2>Research report</h2>
            <p className="subnote">
              {report.method} · {report.evidence.length} sources · semantic
              coverage {report.indexed}/{report.eligible}
            </p>
            {report.model && (
              <p className="subnote">
                {report.model} · {report.prompt_version}
                {report.usage.completion_tokens !== undefined &&
                  " · " + report.usage.completion_tokens + " output tokens"}
              </p>
            )}
            {report.findings.map((f, i) => (
              <p key={i}>
                {f.text}{" "}
                {f.citations.map((n) => (
                  <a className="text-link" key={n} href={"#evidence-" + n}>
                    [{n}]{" "}
                  </a>
                ))}
              </p>
            ))}
            {report.limitations.map((t) => (
              <p key={t} className="subnote">
                {t}
              </p>
            ))}
          </section>
          {report.evidence.map((e) => (
            <section
              className="panel article-body evidence"
              id={"evidence-" + e.number}
              key={e.number}
            >
              <div className="meta">
                <span className="tag">Source {e.number}</span>
                {sourceName[e.source]} · {e.field}
              </div>
              <h2>{e.title}</h2>
              <blockquote>{e.quote}</blockquote>
              <a
                className="text-link"
                href={e.url}
                target="_blank"
                rel="noreferrer"
              >
                Open original ↗
              </a>
              <details>
                <summary>Evidence provenance</summary>
                <dl>
                  {[
                    ["Revision", String(e.version)],
                    ["Collection run", String(e.run_id)],
                    ["Excerpt range", e.start + "–" + e.end + " characters"],
                    ["Full-text rank", e.lexical_rank ?? "—"],
                    ["Semantic rank", e.semantic_rank ?? "—"],
                    ["Raw SHA-256", e.raw_sha256],
                    ["Encoder", report.encoder],
                  ].map(([k, v]) => (
                    <div key={k}>
                      <dt>{k}</dt>
                      <dd>{v}</dd>
                    </div>
                  ))}
                </dl>
              </details>
            </section>
          ))}
        </>
      )}
      <Progress id={project.id} initial={events} status={project.status} />
    </article>
  );
}
