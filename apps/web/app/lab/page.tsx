import Link from "next/link";
import result from "./retrieval.json";
import { getUI, getLocale } from "@/lib/ui";
import { formatDate, languageNames } from "@/lib/locale";
export async function generateMetadata() {
  const t = await getUI();
  return { title: t("Evaluation lab") };
}
export default async function Lab() {
  const [t, locale] = await Promise.all([getUI(), getLocale()]);
  const modes: Record<string, string> = {
    lexical: "Full text",
    semantic: "Semantic",
    hybrid: "Hybrid ranking",
  };
  return (
    <>
      <div className="eyebrow">{t("Research")}</div>
      <div className="heading">
        <h1>{t("Evaluation lab")}</h1>
      </div>
      <p>
        {t(
          "Known-item retrieval on six research questions, each asked in three languages. Each question has one identified paper.",
        )}
      </p>
      <div className="panel article-body">
        <h2>{t("Retrieval benchmark")}</h2>
        <p className="subnote">
          {formatDate(result.measured, locale)} UTC ·{" "}
          {result.corpus.toLocaleString(locale)} {t("Papers")} · {result.model}
        </p>
        <div className="observations">
          <table>
            <thead>
              <tr>
                {[
                  "Interface language",
                  "Retrieval method",
                  "Hits in top 10",
                  "MRR@10",
                  "Median latency",
                ].map((k) => (
                  <th key={k}>{t(k)}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {result.rows.map((r) => (
                <tr key={r.locale + r.mode}>
                  <td>
                    {languageNames[r.locale as keyof typeof languageNames]}
                  </td>
                  <td>{t(modes[r.mode])}</td>
                  <td>
                    {r.hits} / {result.targets.length}
                  </td>
                  <td>{r.mrr.toFixed(3)}</td>
                  <td>{r.median_ms} ms</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="subnote">
          {t(
            "Scores and latency were measured on the local evaluation corpus. A missing target scores zero.",
          )}
        </p>
      </div>
      <section className="panel article-body">
        <h2>{t("Query-level results")}</h2>
        {result.questions[locale].map((q, i) => (
          <details className="lab-case" key={q}>
            <summary>{q}</summary>
            <p>
              <a href={"https://arxiv.org/abs/" + result.targets[i]}>
                arXiv · {result.targets[i]} ↗
              </a>
            </p>
            {result.rows
              .filter((r) => r.locale === locale)
              .map((r) => (
                <p key={r.mode}>
                  {t(modes[r.mode])} ·{" "}
                  {r.ranks[i] === null ? t("Outside top 10") : "#" + r.ranks[i]}
                </p>
              ))}
            <Link
              className="text-link"
              href={
                "/search?source=arxiv&mode=hybrid&q=" + encodeURIComponent(q)
              }
            >
              {t("Run this search")} →
            </Link>
          </details>
        ))}
      </section>
    </>
  );
}
