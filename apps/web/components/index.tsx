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
  const params = await searchParams;
  const { title, source, noun } = views[view];
  const path = "/" + view;
  const choice =
    typeof params.source === "string" &&
    ["arxiv", "github", "rss"].includes(params.source)
      ? (params.source as Source)
      : "";
  const selected = source || choice;
  const q = typeof params.q === "string" ? params.q.slice(0, 200) : "";
  const topic =
    typeof params.topic === "string" ? params.topic.slice(0, 100) : "";
  const n = Number(params.page);
  const page = Number.isSafeInteger(n) && n > 0 && n <= 1000000 ? n : 1;
  const query = new URLSearchParams({ q, topic, page: String(page) });
  if (selected) query.set("source", selected);
  if (view === "knowledge") query.set("saved", "true");
  const [feed, data] = await Promise.all([
    read<Feed>("documents?" + query),
    read<Overview>("overview" + (selected ? "?source=" + selected : "")),
  ]);
  const last = Math.max(1, Math.ceil(feed.total / feed.page_size));
  function href(to: number) {
    return (
      path +
      "?" +
      new URLSearchParams({ q, topic, source: selected, page: String(to) })
    );
  }
  return (
    <>
      <div className="eyebrow">
        <span className="line" /> Discovery
      </div>
      <div className="heading">
        <h1>{title}</h1>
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
            aria-label={view === "papers" ? "Search papers" : "Search records"}
            placeholder={
              view === "knowledge"
                ? "Search saved records, notes and tags"
                : "Search titles and descriptions"
            }
            defaultValue={q}
            maxLength={200}
          />
        </label>
        {!source && (
          <select name="source" aria-label="Data source" defaultValue={choice}>
            <option value="">All sources</option>
            <option value="arxiv">arXiv</option>
            <option value="github">GitHub</option>
            <option value="rss">Hugging Face Blog</option>
          </select>
        )}
        <select name="topic" aria-label="Research subject" defaultValue={topic}>
          <option value="">All subjects</option>
          {data.topics.map((t) => (
            <option key={t.name} value={t.name}>
              {subject(t.name)}
            </option>
          ))}
        </select>
        <Button type="submit">Search</Button>
        {(q || topic || choice) && (
          <Link className="text-link" href={path}>
            Clear
          </Link>
        )}
      </form>
      <section className="panel">
        <div className="section-head">
          <h2>
            {feed.total}{" "}
            {feed.total === 1
              ? noun
              : noun === "repository"
                ? "repositories"
                : noun + "s"}
          </h2>
          <span className="subnote">
            {view === "knowledge"
              ? "Recently saved first"
              : "Latest updated first"}
          </span>
        </div>
        {feed.items.length ? (
          <PaperList papers={feed.items} />
        ) : (
          <Empty
            path={path}
            filtered={Boolean(q || topic || choice || page > 1)}
          />
        )}
        {(last > 1 || page > 1) && (
          <div className="pagination">
            {page > 1 && (
              <Link href={href(Math.min(page - 1, last))}>
                <ChevronLeft size={14} /> Previous
              </Link>
            )}
            <span>
              Page {page} of {last}
            </span>
            {page < last && (
              <Link href={href(page + 1)}>
                Next <ChevronRight size={14} />
              </Link>
            )}
          </div>
        )}
      </section>
    </>
  );
}
