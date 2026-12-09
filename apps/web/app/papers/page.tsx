import Link from "next/link";
import { ChevronLeft, ChevronRight, Search } from "lucide-react";
import { read, subject, type Feed, type Overview } from "@/lib/api";
import { PaperList, Empty } from "@/components/papers";
import { Button } from "@/components/ui/button";
export const metadata = { title: "Paper index" };
type Params = Record<string, string | string[] | undefined>;
export default async function Papers({
  searchParams,
}: {
  searchParams: Promise<Params>;
}) {
  const params = await searchParams;
  const q = typeof params.q === "string" ? params.q.slice(0, 200) : "";
  const topic =
    typeof params.topic === "string" ? params.topic.slice(0, 100) : "";
  const n = Number(params.page);
  const page = Number.isSafeInteger(n) && n > 0 && n <= 1000000 ? n : 1;
  const query = new URLSearchParams({ q, topic, page: String(page) });
  const [feed, data] = await Promise.all([
    read<Feed>("documents?" + query),
    read<Overview>("overview"),
  ]);
  const last = Math.max(1, Math.ceil(feed.total / feed.page_size));
  function href(to: number) {
    return "/papers?" + new URLSearchParams({ q, topic, page: String(to) });
  }
  return (
    <>
      <div className="eyebrow">
        <span className="line" /> Discovery
      </div>
      <div className="heading">
        <h1>Paper index</h1>
      </div>
      <form className="filters" action="/papers" key={q + "|" + topic}>
        <label className="searchbox">
          <Search size={17} />
          <input
            name="q"
            aria-label="Search papers"
            placeholder="Search titles and abstracts"
            defaultValue={q}
            maxLength={200}
          />
        </label>
        <select name="topic" aria-label="Research subject" defaultValue={topic}>
          <option value="">All subjects</option>
          {data.topics.map((t) => (
            <option key={t.name} value={t.name}>
              {subject(t.name)}
            </option>
          ))}
        </select>
        <Button type="submit">Search</Button>
        {(q || topic) && (
          <Link className="text-link" href="/papers">
            Clear
          </Link>
        )}
      </form>
      <section className="panel">
        <div className="section-head">
          <h2>
            {feed.total} {feed.total === 1 ? "paper" : "papers"}
          </h2>
          <span className="subnote">Latest updated first</span>
        </div>
        {feed.items.length ? (
          <PaperList papers={feed.items} />
        ) : (
          <Empty filtered={Boolean(q || topic || page > 1)} />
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
