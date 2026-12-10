import { preferences } from "@/lib/preferences";
import { getUI } from "@/lib/ui";
import type { Ranking } from "@/lib/research";
import Link from "next/link";
import { ChevronLeft, ChevronRight, Search } from "lucide-react";
import {
  read,
  subject,
  type Feed,
  type Overview,
  type Source,
} from "@/lib/api";
import { PaperList, Empty } from "@/components/papers";
import { Button } from "@/components/ui/button";
const views = {
  papers: { title: "Paper index", source: "arxiv", noun: "paper" },
  repositories: { title: "Repositories", source: "github", noun: "repository" },
  industry: { title: "Industry updates", source: "rss", noun: "article" },
  search: { title: "Search intelligence", source: "", noun: "record" },
  knowledge: {
    title: "Knowledge collection",
    source: "",
    noun: "saved record",
  },
} as const;
export type Params = Record<string, string | string[] | undefined>;
export async function Index({
  view,
  searchParams,
}: {
  searchParams: Promise<Params>;
  view: keyof typeof views;
}) {
  const tr = await getUI();
  const params = await searchParams;
  const { title, source, noun } = views[view];
  const path = "/" + view;
  const choice =
    typeof params.source === "string" &&
    ["arxiv", "github", "rss"].includes(params.source)
      ? (params.source as Source)
      : "";
  const selected = source || choice;
  const publisher =
    view === "industry" && typeof params.publisher === "string"
      ? params.publisher.slice(0, 100)
      : "";
  const publishers =
    view === "industry" ? await read<string[]>("insights/publishers") : [];
  const q = typeof params.q === "string" ? params.q.slice(0, 200) : "";
  const topic =
    typeof params.topic === "string" ? params.topic.slice(0, 100) : "";
  const n = Number(params.page);
  const page = Number.isSafeInteger(n) && n > 0 && n <= 1000000 ? n : 1;
  const query = new URLSearchParams({ q, topic, page: String(page) });
  if (publisher) query.set("publisher", publisher);
  if (selected) query.set("source", selected);
  if (view === "knowledge") query.set("saved", "true");
  const defaultMode = view === "search" ? (await preferences()).mode : "hybrid";
  const mode =
    typeof params.mode === "string" &&
    ["hybrid", "literal", "lexical", "semantic"].includes(params.mode)
      ? params.mode
      : defaultMode;
  const ranked = view === "search" && q.trim() && mode !== "literal";
  const [result, data] = await Promise.all([
    ranked
      ? read<Ranking>(
          "search/ranked?" +
            new URLSearchParams({
              q,
              topic,
              mode,
              limit: "20",
              ...(selected ? { source: selected } : {}),
            }),
        )
      : read<Feed>("documents?" + query),
    read<Overview>("overview" + (selected ? "?source=" + selected : "")),
  ]);
  const ranking = "hits" in result ? result : null;
  const feed: Feed =
    "items" in result
      ? result
      : {
          items: result.hits.map((h) => h.document),
          total: result.hits.length,
          page: 1,
          page_size: 20,
        };
  const last = Math.max(1, Math.ceil(feed.total / feed.page_size));
  function href(to: number) {
    return (
      path +
      "?" +
      new URLSearchParams({
        q,
        topic,
        mode,
        source: selected,
        page: String(to),
        ...(publisher ? { publisher } : {}),
      })
    );
  }
  return (
    <>
      <div className="eyebrow">
        <span className="line" /> {tr("Discovery")}{" "}
      </div>
      <div className="heading">
        <h1>{tr(title)}</h1>
        {view === "papers" && (
          <Link className="text-link" href="/research/compare">
            {tr("Paper experiment comparison")} →
          </Link>
        )}
        {view === "knowledge" && (
          <a className="text-link" href="/knowledge/export" download>
            {tr("Export notes and tags")} ↓
          </a>
        )}
      </div>
      <form
        className="filters"
        action={path}
        key={q + "|" + topic + "|" + selected}
      >
        <label className="searchbox">
          <Search size={17} />
          <input
            name="q"
            aria-label={
              view === "papers" ? tr("Search papers") : tr("Search records")
            }
            placeholder={
              view === "knowledge"
                ? tr("Search saved records, notes and tags")
                : tr("Search titles and descriptions")
            }
            defaultValue={q}
            maxLength={200}
          />
        </label>
        {view === "industry" && (
          <select
            name="publisher"
            defaultValue={publisher}
            aria-label={tr("Publisher")}
          >
            <option value="">{tr("All publishers")}</option>
            {publishers.map((x) => (
              <option key={x}>{x}</option>
            ))}
          </select>
        )}
        {!source && (
          <select
            name="source"
            aria-label={tr("Data source")}
            defaultValue={choice}
          >
            <option value="">{tr("All sources")}</option>
            <option value="arxiv">arXiv</option>
            <option value="github">GitHub</option>
            <option value="rss">{tr("Official blogs")}</option>
          </select>
        )}
        <select
          name="topic"
          aria-label={tr("Research subject")}
          defaultValue={topic}
        >
          <option value="">{tr("All subjects")}</option>
          {data.topics.map((t) => (
            <option key={t.name} value={t.name}>
              {tr(subject(t.name))}
            </option>
          ))}
        </select>
        {view === "search" && (
          <select
            aria-label={tr("Retrieval method")}
            name="mode"
            defaultValue={mode}
          >
            <option value="hybrid">{tr("Hybrid ranking")}</option>
            <option value="lexical">{tr("Full text")}</option>
            <option value="semantic">{tr("Semantic")}</option>
            <option value="literal">{tr("Literal keyword")}</option>
          </select>
        )}
        <Button type="submit">{tr("Search")}</Button>
        {(q || topic || choice) && (
          <Link className="text-link" href={path}>
            {tr("Clear")}{" "}
          </Link>
        )}
      </form>
      <section className="panel">
        <div className="section-head">
          <h2>
            {ranking ? tr("Top") + " " : ""}
            {feed.total}{" "}
            {feed.total === 1
              ? tr(noun)
              : noun === "repository"
                ? tr("repositories")
                : tr(noun + "s")}
          </h2>
          <span className="subnote">
            {ranking
              ? mode === "lexical"
                ? tr("Full-text rank")
                : tr("Semantic coverage ·") +
                  " " +
                  ranking.indexed +
                  "/" +
                  ranking.eligible
              : view === "knowledge"
                ? tr("Recently saved first")
                : tr("Latest updated first")}
          </span>
        </div>
        {feed.items.length ? (
          <PaperList papers={feed.items} ranking={ranking ?? undefined} />
        ) : (
          <Empty
            path={path}
            filtered={Boolean(q || topic || publisher || choice || page > 1)}
          />
        )}
        {!ranking && (last > 1 || page > 1) && (
          <div className="pagination">
            {page > 1 && (
              <Link href={href(Math.min(page - 1, last))}>
                <ChevronLeft size={14} /> {tr("Previous")}{" "}
              </Link>
            )}
            <span>
              {tr("Page")} {page} {tr("of")} {last}
            </span>
            {page < last && (
              <Link href={href(page + 1)}>
                {tr("Next")} <ChevronRight size={14} />
              </Link>
            )}
          </div>
        )}
      </section>
    </>
  );
}
