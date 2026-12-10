import { notFound } from "next/navigation";
import Link from "next/link";
import { read } from "@/lib/api";
import { getUI } from "@/lib/ui";
import { queryPath, sourceFilter, type Graph } from "@/lib/insights";
import { GraphExplorer } from "@/components/graph-explorer";
export async function generateMetadata() {
  const t = await getUI();
  return { title: t("Knowledge graph") };
}
export default async function GraphPage({
  searchParams,
}: {
  searchParams: Promise<{
    document_id?: string;
    topic?: string;
    days?: string;
    source?: string;
    period?: string;
    page?: string;
  }>;
}) {
  const params = await searchParams,
    t = await getUI(),
    id = params.document_id;
  if (id !== undefined && !/^[1-9]\d{0,9}$/.test(id)) notFound();
  const days = ["7", "30", "90"].includes(params.days ?? "")
    ? params.days
    : undefined;
  const source = sourceFilter(params.source),
    period = params.period === "previous" ? "previous" : "current";
  const page = params.page ?? "1";
  if (!/^[1-9]\d{0,5}$/.test(page)) notFound();
  const scope = id
    ? { document_id: id }
    : { topic: params.topic, source, days, period, page };
  const graph = await read<Graph>(queryPath("insights/graph", scope));
  const bibliography = !id
    ? await read<{ document_id: number; title: string; references: number }[]>(
        "insights/bibliography",
      )
    : [];
  return (
    <>
      <div className="eyebrow">
        <span className="line" />
        {t("Source relationships")}
      </div>
      <div className="heading">
        <h1>{t("Knowledge graph")}</h1>
      </div>
      <p className="subnote graph-intro">
        {t(
          "Select a connection to inspect its source. Follow a technology or document to explore its other relationships.",
        )}
      </p>
      <form className="filters graph-filters" action="/graph">
        <label>
          {t("Technology")}{" "}
          <select
            name="topic"
            defaultValue={graph.focus.topic ?? graph.choices[0]?.slug}
          >
            {graph.choices.map((x) => (
              <option key={x.slug} value={x.slug}>
                {t(x.label)}
              </option>
            ))}
          </select>
        </label>
        {days && <input type="hidden" name="days" value={days} />}
        {source && <input type="hidden" name="source" value={source} />}
        {days && <input type="hidden" name="period" value={period} />}
        <button className="range" type="submit">
          {t("Explore")}
        </button>
        {days && (
          <Link
            className="text-link"
            href={queryPath("/graph", { topic: graph.focus.topic })}
          >
            {t("Show all time")}
          </Link>
        )}
      </form>
      <GraphExplorer
        key={JSON.stringify(scope)}
        data={graph}
        days={days}
        period={period}
        source={source}
        page={id ? 1 : Number(page)}
      />
      {bibliography.length > 0 && (
        <section className="panel article-body">
          <h2>{t("Explore paper citations")}</h2>
          {bibliography.map((b) => (
            <p key={b.document_id}>
              <Link
                className="text-link"
                href={"/graph?document_id=" + b.document_id}
              >
                {b.title} ↗
              </Link>{" "}
              · {b.references} {t("References")}
            </p>
          ))}
        </section>
      )}
    </>
  );
}
