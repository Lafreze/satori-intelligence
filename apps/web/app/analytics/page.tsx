import Link from "next/link";
import { read, sourceName, date, type Source } from "@/lib/api";
export const metadata = { title: "Research analytics" };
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
  searchParams: Promise<{ days?: string }>;
}) {
  const selected = (await searchParams).days;
  const days = selected === "7" || selected === "90" ? selected : "30";
  const data = await read<Report>("analytics?days=" + days);
  const daily = new Map<string, Partial<Record<Source, number>>>();
  for (const row of data.daily) {
    const counts = daily.get(row.day) ?? {};
    counts[row.source] = row.count;
    daily.set(row.day, counts);
  }
  return (
    <>
      <div className="eyebrow">
        <span className="line" /> Workspace analytics
      </div>
      <div className="heading">
        <h1>Index activity</h1>
      </div>
      <div className="filters">
        {["7", "30", "90"].map((n) => (
          <Link
            key={n}
            aria-current={days === n ? "page" : undefined}
            className="range"
            href={"/analytics?days=" + n}
          >
            {n} days
          </Link>
        ))}
        <span className="subnote">
          {date(data.since)} – {date(data.until)} UTC
        </span>
      </div>
      <section className="panel article-body">
        <h2>Collection quality</h2>
        <p className="subnote">
          Finished live requests in this period, including historical backfill
          pages.
        </p>
        <div className="observations">
          <table>
            <thead>
              <tr>
                <th>Source</th>
                <th>Completed</th>
                <th>Partial</th>
                <th>Failed</th>
                <th>Success rate</th>
              </tr>
            </thead>
            <tbody>
              {data.sources.map((s) => (
                <tr key={s.source}>
                  <td>{sourceName[s.source]}</td>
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
          <p>No finished live requests in this period.</p>
        )}
      </section>
      <section className="panel article-body">
        <h2>Publications in the index</h2>
        <p className="subnote">
          Counts use the original publication date, or creation date for
          repositories. Days with indexed publications are shown.
        </p>
        <div className="observations">
          <table>
            <thead>
              <tr>
                <th>Day (UTC)</th>
                <th>Papers</th>
                <th>Repositories</th>
                <th>Blog posts</th>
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
        {!daily.size && <p>No publications in this period.</p>}
      </section>
    </>
  );
}
