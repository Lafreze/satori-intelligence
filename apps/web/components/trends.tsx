import { preferences } from "@/lib/preferences";
import Link from "next/link";
import { ArrowRight, ArrowUpRight, Network, TrendingUp } from "lucide-react";
import { getUI, getLocale } from "@/lib/ui";
import { read, sourceName, type Source } from "@/lib/api";
import { queryPath, type TrendReport } from "@/lib/insights";

function line(values: number[], height: number, width: number, max: number) {
  return values
    .map(
      (v, i) =>
        (i ? "L" : "M") +
        ((i * width) / (values.length - 1)).toFixed(1) +
        " " +
        (height - 2 - ((height - 4) * v) / max).toFixed(1),
    )
    .join(" ");
}

export async function OverviewSignals() {
  const [t, report, prefs] = await Promise.all([
    getUI(),
    read<TrendReport>("insights/trends?days=30"),
    preferences(),
  ]);
  const followed = report.topics.filter((x) => prefs.topics.includes(x.slug));
  const leading = followed.length
    ? followed
    : report.topics.filter((topic) => topic.current > 0).slice(0, 3);
  return (
    <section className="panel signals-preview">
      <div className="section-head">
        <h2>
          <TrendingUp size={19} />
          {t("Industry and technology trends")}
        </h2>
        <Link className="text-link" href="/analytics">
          {t("Explore trends")} <ArrowRight size={14} />
        </Link>
      </div>
      <p className="subnote">
        {t(
          followed.length
            ? "Followed technologies"
            : "Most mentioned technologies",
        )}{" "}
        · {t("30 complete days")} · UTC
      </p>
      <div className="signal-grid">
        {!leading.length && (
          <p className="subnote">
            {t("No tracked technologies were mentioned in this period.")}
          </p>
        )}
        {leading.map((x) => (
          <Link
            key={x.slug}
            className="signal-tile"
            href={"/analytics?days=30&topic=" + x.slug}
          >
            <span>{t(x.label)}</span>
            <div>
              <strong>{x.current.toLocaleString()}</strong>
              <svg aria-hidden="true" viewBox="0 0 90 26">
                <path
                  d={line(
                    x.series.slice(30),
                    26,
                    90,
                    Math.max(1, ...x.series.slice(30)),
                  )}
                />
              </svg>
            </div>
          </Link>
        ))}
      </div>
      <Link href="/graph" className="graph-entry">
        <Network size={16} />
        {t("Explore the knowledge graph")} <ArrowRight size={14} />
      </Link>
    </section>
  );
}

export async function TrendPanel({
  data,
  days,
  source,
  slug,
}: {
  data: TrendReport;
  days: string;
  source?: Source;
  slug?: string;
}) {
  const t = await getUI(),
    locale = await getLocale(),
    ndays = Number(days),
    selected = data.topics.find((x) => x.slug === slug) ?? data.topics[0];
  if (!selected) return null;
  const route = (topic: string, s?: Source) =>
    queryPath("/analytics", { days, topic, source: s });
  const evidence = (period: string) =>
    queryPath("/graph", { days, period, source, topic: selected.slug });
  const current = selected.series.slice(ndays),
    previous = selected.series.slice(0, ndays),
    max = Math.max(1, ...current, ...previous);
  const diff =
    selected.share_change === null
      ? "—"
      : new Intl.NumberFormat(locale, {
          signDisplay: "exceptZero",
          maximumFractionDigits: 2,
        }).format(selected.share_change);
  return (
    <section className="panel trend-panel">
      <div className="section-head">
        <h2>{t("Industry and technology trends")}</h2>
        <TrendingUp size={18} />
      </div>
      <div className="trend-pad">
        <div className="signal-sources">
          {([undefined, "arxiv", "github", "rss"] as const).map((s) => (
            <Link
              key={s ?? "all"}
              href={route(selected.slug, s)}
              aria-current={source === s ? "page" : undefined}
            >
              {s ? t(sourceName[s]) : t("All sources")}
            </Link>
          ))}
        </div>
        <p className="subnote">
          {t(
            "Each record counts once per technology when a tracked phrase appears in its title or description. Share is relative to all indexed records from the selected sources in each period.",
          )}
        </p>
        <div className="trend-layout">
          <div className="topic-menu" aria-label={t("Tracked technologies")}>
            {data.topics.map((x) => (
              <Link
                key={x.slug}
                href={route(x.slug, source)}
                aria-current={selected.slug === x.slug ? "page" : undefined}
              >
                <span>{t(x.label)}</span>
                <b>{x.current.toLocaleString(locale)}</b>
              </Link>
            ))}
          </div>
          <div className="trend-chart">
            <h3>{t(selected.label)}</h3>
            <div className="signal-stats">
              <div>
                <strong>{selected.current.toLocaleString(locale)}</strong>
                <small>{t("Current period")}</small>
              </div>
              <div>
                <strong>{selected.previous.toLocaleString(locale)}</strong>
                <small>{t("Previous period")}</small>
              </div>
              <div>
                <strong>{diff}</strong>
                <small>{t("Share change (pp)")}</small>
              </div>
            </div>
            <div className="chart-legend">
              <span>{t("Current period")}</span>
              <span>{t("Previous period")}</span>
            </div>
            <div className="plot">
              <small>{max}</small>
              <svg
                role="img"
                aria-label={t("Daily matching records")}
                viewBox="0 0 480 100"
                preserveAspectRatio="none"
              >
                <path className="gridline" d="M0 2H480 M0 50H480 M0 98H480" />
                <path className="prior" d={line(previous, 100, 480, max)} />
                <path className="current" d={line(current, 100, 480, max)} />
              </svg>
              <small>0</small>
            </div>
            <div className="chart-dates">
              <span>{data.since}</span>
              <span>{data.until} UTC</span>
            </div>
            <p className="subnote">
              {t("Indexed records in each period")} ·{" "}
              {data.current.toLocaleString(locale)} /{" "}
              {data.previous.toLocaleString(locale)}
            </p>
            <div className="evidence-links">
              <Link href={evidence("current")}>
                {t("Current evidence")} <ArrowUpRight size={14} />
              </Link>
              <Link href={evidence("previous")}>
                {t("Previous evidence")} <ArrowUpRight size={14} />
              </Link>
            </div>
            <details className="daily-values">
              <summary>{t("Daily values and source coverage")}</summary>
              <p>
                {(["arxiv", "github", "rss"] as const)
                  .map(
                    (s) => t(sourceName[s]) + " " + (selected.sources[s] ?? 0),
                  )
                  .join(" · ")}
              </p>
              <table>
                <thead>
                  <tr>
                    <th>{t("Current period")}</th>
                    <th>{t("Records")}</th>
                    <th>{t("Previous period")}</th>
                    <th>{t("Records")}</th>
                  </tr>
                </thead>
                <tbody>
                  {current.map((v, i) => (
                    <tr key={i}>
                      <td>{utcDay(data.since, i)}</td>
                      <td>{v}</td>
                      <td>{utcDay(data.start, i)}</td>
                      <td>{previous[i]}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </details>
          </div>
        </div>
        <details className="article-body comparison">
          <summary>{t("Compare tracked technologies")}</summary>
          <div className="observations">
            <table>
              <thead>
                <tr>
                  {[
                    "Technology",
                    "Current period",
                    "Previous period",
                    "Share change (pp)",
                  ].map((k) => (
                    <th key={k}>{t(k)}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {data.topics.map((x) => (
                  <tr key={x.slug}>
                    <td>
                      <Link className="text-link" href={route(x.slug, source)}>
                        {t(x.label)}
                      </Link>
                    </td>
                    <td>{x.current}</td>
                    <td>{x.previous}</td>
                    <td>
                      {x.share_change === null
                        ? "—"
                        : x.share_change.toLocaleString(locale, {
                            signDisplay: "exceptZero",
                          })}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </details>
        {(!source || source === "rss") && (
          <section className="article-body comparison">
            <h3>
              {t("Publisher coverage")} · {t(selected.label)}
            </h3>
            {data.publishers.some((p) => p.topic === selected.slug) ? (
              <div className="observations">
                <table>
                  <thead>
                    <tr>
                      {["Publisher", "Current period", "Previous period"].map(
                        (k) => (
                          <th key={k}>{t(k)}</th>
                        ),
                      )}
                    </tr>
                  </thead>
                  <tbody>
                    {data.publishers
                      .filter((p) => p.topic === selected.slug)
                      .map((p) => (
                        <tr key={p.publisher}>
                          <td>
                            <Link
                              className="text-link"
                              href={queryPath("/industry", {
                                publisher: p.publisher,
                              })}
                            >
                              {p.publisher}
                            </Link>
                          </td>
                          <td>{p.current}</td>
                          <td>{p.previous}</td>
                        </tr>
                      ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <p className="subnote">
                {t("No publisher mentions in either period.")}
              </p>
            )}
          </section>
        )}
      </div>
    </section>
  );
}
function utcDay(start: string, i: number) {
  return new Date(Date.parse(start) + 86400000 * i).toISOString().slice(0, 10);
}
export async function RepoMomentum({
  items,
}: {
  items: TrendReport["repositories"];
}) {
  const t = await getUI(),
    locale = await getLocale();
  return (
    <section className="panel article-body">
      <h2>{t("Repository momentum")}</h2>
      <p className="subnote">
        {t(
          "Compare the first and last star counts observed in the selected period. A single observation has no change estimate.",
        )}
      </p>
      {items.length ? (
        <div className="observations">
          <table>
            <thead>
              <tr>
                {[
                  "Repository",
                  "Observed interval (UTC)",
                  "Observations",
                  "Star change",
                ].map((k) => (
                  <th key={k}>{t(k)}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {items.map((r) => (
                <tr key={r.id}>
                  <td>
                    <Link className="text-link" href={"/documents/" + r.id}>
                      {r.title}
                    </Link>
                  </td>
                  <td>
                    {r.first_at.slice(0, 10)} → {r.last_at.slice(0, 10)}
                  </td>
                  <td>{r.observations}</td>
                  <td>
                    {r.observations > 1
                      ? new Intl.NumberFormat(locale, {
                          signDisplay: "exceptZero",
                        }).format(r.last_stars - r.first_stars)
                      : "—"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <p>{t("No repository observations in this period.")}</p>
      )}
    </section>
  );
}
