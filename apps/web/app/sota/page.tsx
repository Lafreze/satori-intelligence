import Link from "next/link";
import { read } from "@/lib/api";
import { getLocale, getUI } from "@/lib/ui";
import { formatDate } from "@/lib/locale";
type Board = {
  name: string;
  field: string;
  protocol: string;
  count: number;
  entries: { model: string; score: number; link?: string }[];
};
type Source = {
  source: string;
  revision: string;
  date: string;
  url: string;
  snapshot: string;
  boards: Board[];
};
export async function generateMetadata() {
  return { title: (await getUI())("Benchmark leaders") };
}
export default async function Page({
  searchParams,
}: {
  searchParams: Promise<{ field?: string }>;
}) {
  const [sources, params, t, locale] = await Promise.all([
    read<Source[]>("leaderboards"),
    searchParams,
    getUI(),
    getLocale(),
  ]);
  const fields = Array.from(
    new Set(sources.flatMap((s) => s.boards.map((b) => b.field))),
  );
  const selected = fields.includes(params.field ?? "") ? params.field : "";
  return (
    <>
      <div className="eyebrow">SOTA</div>
      <div className="heading">
        <h1>{t("Benchmark leaders")}</h1>
      </div>
      <p>
        {t(
          "Top five entries and ties from each official benchmark, grouped by evaluation protocol. Dates refer to the source revision.",
        )}
      </p>
      <nav className="filters" aria-label={t("Research field")}>
        {["", ...fields].map((f) => (
          <Link
            key={f}
            href={f ? "/sota?field=" + encodeURIComponent(f) : "/sota"}
            className="range"
            aria-current={selected === f ? "page" : undefined}
          >
            {t(f || "All fields")}
          </Link>
        ))}
      </nav>
      {sources.flatMap((s) =>
        s.boards
          .filter((b) => !selected || b.field === selected)
          .map((b) => (
            <section key={b.name + b.protocol} className="panel article-body">
              <div className="eyebrow">{t(b.field)}</div>
              <h2>{b.name}</h2>
              <p>{t(b.protocol)}</p>
              <p className="subnote">
                {t("Source revision")} · {formatDate(s.date, locale)}　
                {t("Ranked entries")} · {b.count}
              </p>
              <div className="experiment-scroll">
                <table className="experiment-results leaderboard-results">
                  <thead>
                    <tr>
                      <th>{t("Rank")}</th>
                      <th>{t("Model")}</th>
                      <th>{t("Score")} (%)</th>
                    </tr>
                  </thead>
                  <tbody>
                    {b.entries.map((e) => (
                      <tr key={e.model}>
                        <td>
                          {b.entries.findIndex((x) => x.score === e.score) + 1}
                        </td>
                        <th scope="row">
                          {e.link ? (
                            <a className="text-link" href={e.link}>
                              {e.model} ↗
                            </a>
                          ) : (
                            e.model
                          )}
                        </th>
                        <td>{e.score.toLocaleString(locale)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <p>
                <a className="text-link" href={s.url}>
                  {t("Official leaderboard")} ↗
                </a>
                　
                <a className="text-link" href={s.snapshot}>
                  {t("Source snapshot")} · {s.revision.slice(0, 7)} ↗
                </a>
              </p>
            </section>
          )),
      )}
    </>
  );
}
