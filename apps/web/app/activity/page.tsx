import { read, sourceName, type Run } from "@/lib/api";
export const metadata = { title: "Ingestion runs" };
export default async function Activity() {
  const runs = await read<Run[]>("runs");
  return (
    <>
      <div className="eyebrow">
        <span className="line" /> Data pipeline
      </div>
      <div className="heading">
        <h1>Ingestion runs</h1>
      </div>
      <section className="panel">
        <div className="section-head">
          <h2>Recent activity</h2>
          <span className="subnote">Latest 25 runs</span>
        </div>
        {!runs.length && (
          <p className="empty">Waiting for the first collection run.</p>
        )}
        {runs.map((run) => (
          <details key={run.id} className="run">
            <summary>
              <b>
                {sourceName[run.source]} · Run {run.id}
              </b>
              <span>
                {new Date(run.started_at)
                  .toISOString()
                  .replace("T", " ")
                  .slice(0, 16)}{" "}
                UTC
              </span>
              <strong className="tag">{run.status}</strong>
            </summary>
            <dl>
              <div>
                <dt>Records</dt>
                <dd>
                  {run.applied} applied · {run.unchanged} unchanged
                </dd>
              </div>
              <div>
                <dt>Request</dt>
                <dd>{run.request_url}</dd>
              </div>
              <div>
                <dt>Raw SHA-256</dt>
                <dd>{run.raw_sha256 ?? "No response archived"}</dd>
              </div>
            </dl>
            {run.errors.map((issue, i) => (
              <p key={i} className="issue">
                {issue.stage}
                {issue.entry ? " · entry " + issue.entry : ""} — {issue.message}
              </p>
            ))}
          </details>
        ))}
      </section>
    </>
  );
}
