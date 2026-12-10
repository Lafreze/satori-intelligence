import { preferences } from "@/lib/preferences";
import { formatDate } from "@/lib/locale";
import { getUI, getLocale } from "@/lib/ui";
import { TrendPanel, RepoMomentum } from "@/components/trends";
import { sourceFilter, queryPath, type TrendReport } from "@/lib/insights";
import Link from "next/link";
import { read, sourceName, type Source } from "@/lib/api";
export async function generateMetadata() {
  const t = await getUI();
  return { title: t("Research analytics") };
}
type Report = {
  since: string;
  until: string;
  sources: {
    source: Source;
    completed: number;
    partial: number;
    failed: number;
    first_run: string;
    last_run: string;
  }[];
  daily: { day: string; source: Source; count: number }[];
};
export default async function Analytics({
  searchParams,
}: {
  searchParams: Promise<{ days?: string; source?: string; topic?: string }>;
}) {
  const tr = await getUI();
  const locale = await getLocale();
  const params = await searchParams,
    selected = params.days ?? (await preferences()).days,
    source = sourceFilter(params.source);
  const days = selected === "7" || selected === "90" ? selected : "30";
  const [data, trends, coverage] = await Promise.all([
    read<Report>("analytics?days=" + days),
    read<{
      start: string;
      until: string;
      sources: {
        source: Source;
        days: number;
        completed: number;
        requests: number;
      }[];
    }>("insights/coverage"),
    read<TrendReport>(queryPath("insights/trends", { days, source })),
  ]);
  const daily = new Map<string, Partial<Record<Source, number>>>();
  for (const row of data.daily) {
    const counts = daily.get(row.day) ?? {};
    counts[row.source] = row.count;
    daily.set(row.day, counts);
  }
  return (
    <>
      <div className="eyebrow">
        <span className="line" /> {tr("Workspace analytics")}{" "}
      </div>
      <div className="heading">
        <h1>{tr("Index activity")}</h1>
      </div>
      <div className="filters">
        {["7", "30", "90"].map((n) => (
          <Link
            key={n}
            aria-current={days === n ? "page" : undefined}
            className="range"
            href={queryPath("/analytics", {
              days: n,
              source,
              topic: params.topic,
            })}
          >
            {n} {tr("days")}{" "}
          </Link>
        ))}
        <span className="subnote">
          {formatDate(trends.since, locale)} –{" "}
          {formatDate(trends.until, locale)} UTC
        </span>
      </div>
      <TrendPanel
        data={trends}
        days={days}
        source={source}
        slug={params.topic}
      />
      {(!source || source === "github") && (
        <RepoMomentum items={trends.repositories} />
      )}
      <section className="panel article-body">
        <h2>{tr("30-day collection coverage")}</h2>
        <p className="subnote">
          {coverage.start} – {coverage.until} UTC ·{" "}
          {tr(
            "Days with a recorded routine fetch. Replays and historical backfills are excluded.",
          )}
        </p>
        <div className="observations">
          <table>
            <thead>
              <tr>
                {[
                  "Source",
                  "Observed days",
                  "Completed requests",
                  "Success rate",
                ].map((k) => (
                  <th key={k}>{tr(k)}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {(["arxiv", "github", "rss"] as const).map((s) => {
                const row = coverage.sources.find((r) => r.source === s);
                return (
                  <tr key={s}>
                    <td>{tr(sourceName[s])}</td>
                    <td>{row?.days ?? 0} / 30</td>
                    <td>
                      {row?.completed ?? 0} / {row?.requests ?? 0}
                    </td>
                    <td>
                      {row?.requests
                        ? ((100 * row.completed) / row.requests).toFixed(1) +
                          "%"
                        : "—"}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </section>
      <section className="panel article-body">
        <h2>{tr("Collection quality")}</h2>
        <p className="subnote">
          {tr("All sources")} · {data.since} – {data.until} UTC
        </p>
        <p className="subnote">
          {tr(
            "Finished live requests in this period, including historical backfill pages.",
          )}{" "}
        </p>
        <div className="observations">
          <table>
            <thead>
              <tr>
                <th>{tr("Source")}</th>
                <th>{tr("Completed")}</th>
                <th>{tr("Partial")}</th>
                <th>{tr("Failed")}</th>
                <th>{tr("Success rate")}</th>
              </tr>
            </thead>
            <tbody>
              {data.sources.map((s) => (
                <tr key={s.source}>
                  <td>{tr(sourceName[s.source])}</td>
                  <td>{s.completed}</td>
                  <td>{s.partial}</td>
                  <td>{s.failed}</td>
                  <td>
                    {(
                      (100 * s.completed) /
                      (s.completed + s.partial + s.failed)
                    ).toFixed(1)}
                    %
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {!data.sources.length && (
          <p>{tr("No finished live requests in this period.")}</p>
        )}
      </section>
      <section className="panel article-body">
        <h2>{tr("Publications in the index")}</h2>
        <p className="subnote">
          {tr("All sources")} · {data.since} – {data.until} UTC
        </p>
        <p className="subnote">
          {tr(
            "Counts use the original publication date, or creation date for repositories. Days with indexed publications are shown.",
          )}{" "}
        </p>
        <div className="observations">
          <table>
            <thead>
              <tr>
                <th>{tr("Day (UTC)")}</th>
                <th>{tr("Papers")}</th>
                <th>{tr("Repositories")}</th>
                <th>{tr("Blog posts")}</th>
              </tr>
            </thead>
            <tbody>
              {Array.from(daily)
                .reverse()
                .map(([day, counts]) => (
                  <tr key={day}>
                    <td>{day}</td>
                    <td>{counts.arxiv ?? 0}</td>
                    <td>{counts.github ?? 0}</td>
                    <td>{counts.rss ?? 0}</td>
                  </tr>
                ))}
            </tbody>
          </table>
        </div>
        {!daily.size && <p>{tr("No publications in this period.")}</p>}
      </section>
    </>
  );
}
