import { getUI } from "@/lib/ui";
import { requireOwner } from "@/lib/access";
import { read, sourceName, type Run } from "@/lib/api";
export async function generateMetadata() {
  const t = await getUI();
  return { title: t("Ingestion runs") };
}
export default async function Activity() {
  const tr = await getUI();
  await requireOwner();
  const runs = await read<Run[]>("runs");
  return (
    <>
      <div className="eyebrow">
        <span className="line" /> {tr("Data pipeline")}{" "}
      </div>
      <div className="heading">
        <h1>{tr("Ingestion runs")}</h1>
      </div>
      <section className="panel">
        <div className="section-head">
          <h2>{tr("Recent activity")}</h2>
          <span className="subnote">{tr("Latest 25 runs")}</span>
        </div>
        {!runs.length && (
          <p className="empty">{tr("Waiting for the first collection run.")}</p>
        )}
        {runs.map((run) => (
          <details key={run.id} className="run">
            <summary>
              <b>
                {tr(sourceName[run.source])} {tr("· Run")} {run.id}
              </b>
              <span>
                {new Date(run.started_at)
                  .toISOString()
                  .replace("T", " ")
                  .slice(0, 16)}{" "}
                UTC
              </span>
              <strong className="tag">{tr(run.status)}</strong>
            </summary>
            <dl>
              <div>
                <dt>{tr("Records")}</dt>
                <dd>
                  {run.applied} {tr("applied ·")} {run.unchanged}{" "}
                  {tr("unchanged")}{" "}
                </dd>
              </div>
              <div>
                <dt>{tr("Request")}</dt>
                <dd>{run.request_url}</dd>
              </div>
              <div>
                <dt>{tr("Raw SHA-256")}</dt>
                <dd>{run.raw_sha256 ?? tr("No response archived")}</dd>
              </div>
            </dl>
            {run.errors.map((issue, i) => (
              <p key={i} className="issue">
                {issue.stage}
                {issue.entry
                  ? " " + tr("· entry") + " " + issue.entry
                  : ""} — {issue.message}
              </p>
            ))}
          </details>
        ))}
      </section>
    </>
  );
}
