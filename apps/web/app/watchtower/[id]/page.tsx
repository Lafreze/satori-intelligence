import { EvidenceReceipt } from "@/components/artifact-graph";
import { artifactPath } from "@/lib/artifacts";
import Link from "next/link";
import { notFound } from "next/navigation";
import { read, sourceName } from "@/lib/api";
import { isOwner } from "@/lib/access";
import { getUI, getLocale } from "@/lib/ui";
import { type WatchDetail, schedule, japanTime } from "@/lib/watchtower";
import { Button } from "@/components/ui/button";
import { WatchForm } from "@/components/watch-form";
import { WatchRefresh } from "@/components/watch-refresh";
import { changeWatch } from "../actions";
export default async function Topic({
  params,
  searchParams,
}: {
  params: Promise<{ id: string }>;
  searchParams: Promise<{ before?: string }>;
}) {
  const { id } = await params,
    { before } = await searchParams;
  if (!/^\d{1,10}$/.test(id) || (before && !/^\d{1,10}$/.test(before)))
    notFound();
  const owner = await isOwner(),
    t = await getUI(),
    locale = await getLocale();
  const w = await read<WatchDetail>(
    "watchtower/" +
      id +
      "?public_only=" +
      !owner +
      (before ? "&before=" + before : ""),
  );
  return (
    <article className="detail">
      <Link className="text-link" href="/watchtower">
        ← {t("Watchtower")}
      </Link>
      <div className="eyebrow">{t("Tracking topic")}</div>
      <h1>{w.name}</h1>
      <div className="meta">
        <span className="tag">{t(w.active ? "Tracking" : "Paused")}</span>
        {schedule(w, t)} ·{" "}
        {w.settings.sources.map((s) => t(sourceName[s])).join(" / ")}
      </div>
      <p>{w.settings.keywords.join(" · ")}</p>
      {w.active && (
        <p className="subnote">
          {t("Next update")} · {japanTime(w.next_run, locale)}
        </p>
      )}
      {owner && (
        <>
          <div className="watch-controls">
            {(w.active ? ["run", "pause"] : ["resume"]).map((a) => (
              <form key={a} action={changeWatch.bind(null, w.id, a)}>
                <Button variant="outline">
                  {t(
                    a === "run"
                      ? "Run now"
                      : a === "pause"
                        ? "Pause tracking"
                        : "Resume tracking",
                  )}
                </Button>
              </form>
            ))}
          </div>
          <details className="panel article-body watch-edit">
            <summary>{t("Topic settings")}</summary>
            <WatchForm watch={w} />
          </details>
        </>
      )}
      {w.public && (
        <div className="evidence-links">
          <a href={`/watchtower/${w.id}/feed`}>
            {t("Subscribe to reports")} · RSS
          </a>
          <a href={`/watchtower/${w.id}/feed?alerts=1`}>
            {t("Alerts only")} · RSS
          </a>
        </div>
      )}
      <h2>{t("Report history")}</h2>
      {!w.reports.length && (
        <p className="panel article-body">
          {t("Waiting for the first update.")}
        </p>
      )}
      {w.reports.map((r) => (
        <div
          className="panel article-body watch-report"
          key={r.id}
          id={"report-" + r.id}
        >
          <div className="meta">
            <time>{japanTime(r.created_at, locale)}</time>
            {r.alert && <span className="tag">{t("Change alert")}</span>}
          </div>
          <h2>{r.summary}</h2>
          {r.remaining > 0 && (
            <p>
              {t("Matching records awaiting a later report")} · {r.remaining}
            </p>
          )}
          {r.developments?.map((d) => (
            <section key={d.key} className="artifact-edge">
              <div className="meta">
                <span className="tag">{t(d.kind)}</span>
                <time>{japanTime(d.date, locale)}</time>
              </div>
              <h3>
                <Link href={artifactPath(d.paper)}>{d.paper_title}</Link>
              </h3>
              <a
                className="text-link"
                href={d.target}
                rel="noreferrer"
                target="_blank"
              >
                {d.target_title} ↗
              </a>
              <blockquote>{d.evidence[d.evidence.length - 1].quote}</blockquote>
              <details>
                <summary>{t("Relationship evidence")}</summary>
                {d.evidence.map((e) => (
                  <div key={e.subject + e.relation + e.object}>
                    <strong>{t(e.relation)}</strong>
                    <EvidenceReceipt e={e} />
                  </div>
                ))}
              </details>
            </section>
          ))}
          {!r.items.length && !r.developments?.length && (
            <p>{t("No new matching records or revisions.")}</p>
          )}
          {r.items.map((item) => (
            <section key={item.document_id}>
              <div className="meta">
                <span className="tag">
                  {t(item.previous ? "Updated" : "New")}
                </span>
                {t(sourceName[item.source])} · {item.external_id} · v
                {item.version}
              </div>
              <h3>
                <a
                  className="text-link"
                  href={item.url}
                  target="_blank"
                  rel="noreferrer"
                >
                  {item.title} ↗
                </a>
              </h3>
              {r.template === "brief" && <p>{item.excerpt}</p>}
              {item.previous && (
                <div className="subnote">
                  {t("Previous observation")} · v{item.previous.version} ·{" "}
                  {japanTime(item.previous.updated_at, locale)} → v
                  {item.version} · {japanTime(item.updated_at, locale)}
                  {item.previous.title !== item.title && (
                    <p>
                      {item.previous.title} → {item.title}
                    </p>
                  )}
                  {item.previous.excerpt !== item.excerpt && (
                    <details>
                      <summary>{t("Excerpt changes")}</summary>
                      <p>
                        <del>{item.previous.excerpt}</del>
                      </p>
                      <p>
                        <ins>{item.excerpt}</ins>
                      </p>
                    </details>
                  )}
                  {Object.entries(item.metrics)
                    .filter(([k, v]) => item.previous?.metrics[k] !== v)
                    .map(([k, v]) => (
                      <p key={k}>
                        {t(k)} · {item.previous?.metrics[k] ?? "—"} → {v}
                      </p>
                    ))}
                </div>
              )}
              <details>
                <summary>{t("Evidence provenance")}</summary>
                <p>
                  {t("Collection run")} #{item.run_id}
                </p>
                <p className="checksum">SHA-256 · {item.checksum}</p>
              </details>
            </section>
          ))}
        </div>
      ))}
      {w.older && (
        <Link
          className="text-link"
          href={`/watchtower/${w.id}?before=${w.older}`}
        >
          {t("Older reports")} →
        </Link>
      )}
      {before && (
        <Link className="text-link" href={"/watchtower/" + w.id}>
          {t("Latest reports")}
        </Link>
      )}
      {w.active && !before && (
        <WatchRefresh due={w.next_run} pending={w.reports.length === 0} />
      )}
    </article>
  );
}
