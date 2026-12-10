import { ExperimentAudit } from "@/components/experiment-audit";
import { getUI } from "@/lib/ui";
import { requireOwner } from "@/lib/access";
import Link from "next/link";
import { notFound } from "next/navigation";
import { read, sourceName } from "@/lib/api";
import {
  terminal,
  evidenceUrl,
  type Project,
  type Report,
  type ResearchEvent,
} from "@/lib/research";
import { Progress } from "@/components/research-progress";
import { cancelResearch, reviewFinding } from "../actions";
import { Button } from "@/components/ui/button";
export default async function Detail({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const tr = await getUI();
  await requireOwner();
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
  const reviews = report
    ? await read<{ finding: number; verdict: string; note: string }[]>(
        path + "/reviews",
      )
    : [];
  const scope = project.settings;
  const rerun =
    scope.comparison && !scope.include_context
      ? "/research/compare?from=" +
        id +
        "&" +
        new URLSearchParams(
          Object.entries(scope.comparison)
            .filter(([k, v]) => k !== "assertion" && v !== null)
            .map(([k, v]) => [k, k === "full" ? (v ? "1" : "0") : String(v)]),
        )
      : "/research?from=" + id;
  return (
    <article className="detail">
      <Link className="text-link" href="/research">
        {tr("← Research projects")}{" "}
      </Link>
      <div className="eyebrow">
        {tr("Research project ·")} {project.id}
      </div>
      <h1>{project.question}</h1>
      <div className="topic-list">
        <span className="tag">{tr(project.status)}</span>
        <span className="subnote">
          {scope.comparison ? (
            scope.comparison.left + " / " + scope.comparison.right
          ) : (
            <>
              {scope.source ? tr(sourceName[scope.source]) : tr("All sources")}{" "}
              {tr("· up to")} {scope.max_sources} {tr("sources")}
              {scope.since && " " + tr("· from") + " " + scope.since}
              {scope.until && " " + tr("· through") + " " + scope.until}
            </>
          )}
        </span>
      </div>
      {terminal(project.status) ? (
        <Link className="text-link" href={rerun}>
          {tr("Run again with these settings →")}{" "}
        </Link>
      ) : (
        <form action={cancelResearch.bind(null, project.id)}>
          <Button variant="outline">{tr("Cancel project")}</Button>
        </form>
      )}
      {report && (
        <>
          <section className="panel article-body">
            <h2>{tr("Research report")}</h2>
            {(!report.comparison || scope.include_context) && (
              <p className="subnote">
                {tr(report.method)} · {report.evidence.length}{" "}
                {tr("sources · semantic coverage")} {report.indexed}/
                {report.eligible}
              </p>
            )}
            {report.comparison && (
              <p>
                {tr("Dataset comparisons")} · {report.comparison.rows.length}　
                {["Supported", "Conflict", "Insufficient evidence"].map((v) => (
                  <span key={v} className="tag">
                    {tr(v)} ·{" "}
                    {
                      report.comparison!.rows.filter((r) => r.verdict === v)
                        .length
                    }
                  </span>
                ))}
              </p>
            )}
            {report.model && (
              <p className="subnote">
                {report.model} · {report.prompt_version}
                {report.usage.completion_tokens !== undefined &&
                  " · " +
                    report.usage.completion_tokens +
                    " " +
                    tr("output tokens")}
              </p>
            )}
            {report.findings.map((f, i) => (
              <div key={i}>
                <p>
                  {f.text}{" "}
                  {f.citations.map((n) => (
                    <a className="text-link" key={n} href={"#evidence-" + n}>
                      [{n}]{" "}
                    </a>
                  ))}
                </p>
                {report.finding_checks?.[i] && (
                  <div className="subnote">
                    <strong>{tr(report.finding_checks[i].status)}</strong> ·{" "}
                    {tr(report.finding_checks[i].reason)}{" "}
                    {report.finding_checks[i].details.join(" / ")}{" "}
                    {report.finding_checks[i].sources?.map((u) => (
                      <a className="text-link" key={u} href={u}>
                        {tr("Source table")} ↗{" "}
                      </a>
                    ))}
                    {report.table_evidence
                      ?.filter((e) => f.citations.includes(e.number))
                      .map((e) => (
                        <a className="text-link" key={e.number} href={e.url}>
                          [{e.number}] ↗{" "}
                        </a>
                      ))}
                    {report.evidence
                      .filter((e) => f.citations.includes(e.number))
                      .map((e) => (
                        <a
                          className="text-link"
                          key={e.number}
                          href={evidenceUrl(e)}
                        >
                          [{e.number}] ↗{" "}
                        </a>
                      ))}
                  </div>
                )}
                <details className="lab-case">
                  <summary>
                    {tr("Evidence review")} ·{" "}
                    {tr(
                      reviews.find((r) => r.finding === i)?.verdict ??
                        "Unreviewed",
                    )}
                  </summary>
                  <form
                    className="preference-form"
                    action={reviewFinding.bind(null, project.id, i)}
                  >
                    <label>
                      {tr("Verdict")}
                      <select
                        name="verdict"
                        required
                        defaultValue={
                          reviews.find((r) => r.finding === i)?.verdict ?? ""
                        }
                      >
                        <option disabled value="">
                          —
                        </option>
                        {[
                          "Supported",
                          "Partly supported",
                          "Insufficient evidence",
                        ].map((v) => (
                          <option key={v} value={v}>
                            {tr(v)}
                          </option>
                        ))}
                      </select>
                    </label>
                    <label>
                      {tr("Review note")}
                      <textarea
                        name="note"
                        maxLength={2000}
                        defaultValue={
                          reviews.find((r) => r.finding === i)?.note ?? ""
                        }
                      />
                    </label>
                    <Button variant="outline">{tr("Save review")}</Button>
                  </form>
                </details>
              </div>
            ))}
            {report.limitations.map((t) => (
              <p key={t} className="subnote">
                {tr(t)}
              </p>
            ))}
          </section>
          {report.comparison && (
            <ExperimentAudit data={report.comparison} t={tr} />
          )}
          {Boolean(report.table_evidence?.length) && (
            <section className="panel article-body">
              <h2>{tr("Table evidence used in synthesis")}</h2>
              {report.table_evidence?.map((e) => (
                <p key={e.number} id={"evidence-" + e.number}>
                  <a href={e.url} className="text-link">
                    [{e.number}] {e.title} ↗
                  </a>
                  <br />
                  {e.quote}
                </p>
              ))}
            </section>
          )}
          {report.evidence.map((e) => (
            <section
              className="panel article-body evidence"
              id={"evidence-" + e.number}
              key={e.number}
            >
              <div className="meta">
                <span className="tag">
                  {tr("Source")} {e.number}
                </span>
                {tr(sourceName[e.source])} · {tr(e.field)}
              </div>
              <h2>{e.title}</h2>
              <blockquote>{e.quote}</blockquote>
              <a
                className="text-link"
                href={evidenceUrl(e)}
                target="_blank"
                rel="noreferrer"
              >
                {tr("Open original ↗")}{" "}
              </a>
              <details>
                <summary>{tr("Evidence provenance")}</summary>
                <dl>
                  {[
                    [tr("Revision"), String(e.version)],
                    [tr("Collection run"), String(e.run_id)],
                    [
                      tr("Excerpt range"),
                      e.start + "–" + e.end + " " + tr("characters"),
                    ],
                    [tr("Full-text rank"), e.lexical_rank ?? "—"],
                    [tr("Semantic rank"), e.semantic_rank ?? "—"],
                    [tr("Raw SHA-256"), e.raw_sha256],
                    [tr("Encoder"), report.encoder],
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
