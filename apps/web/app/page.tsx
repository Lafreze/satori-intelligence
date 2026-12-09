import Link from "next/link";
import {
  ArrowRight,
  ArrowUpRight,
  BookOpenText,
  CalendarDays,
  Layers,
  Radio,
  Rss,
  Telescope,
} from "lucide-react";
import { Field } from "@/components/field";
import { Coverage, Empty, PaperList } from "@/components/papers";
import {
  read,
  date,
  sourceName,
  recordPath,
  type Feed,
  type Overview,
} from "@/lib/api";

export default async function Dashboard() {
  const [feed, data] = await Promise.all([
    read<Feed>("documents?page_size=6"),
    read<Overview>("overview"),
  ]);
  const [lead, ...rest] = feed.items;
  return (
    <>
      <div className="eyebrow">
        <span className="line" /> Research workspace
      </div>
      <div className="heading">
        <h1>Intelligence brief</h1>
        <span className="today">
          <CalendarDays size={14} />
          {date(new Date().toISOString(), true)} UTC
        </span>
      </div>
      <section className="feature">
        <Field />
        <div className="feature-copy">
          <div className="feature-kicker">
            <Telescope size={16} /> LATEST IN THE INDEX
          </div>
          <h2>{lead?.title ?? "Your research index starts here"}</h2>
          <div className="feature-footer">
            {lead ? (
              <>
                <Link href={recordPath(lead)}>
                  {lead.type === "paper" ? "Read paper" : "View record"}{" "}
                  <ArrowUpRight size={14} />
                </Link>
                <span>
                  {sourceName[lead.source]} · {lead.primary_topic}
                </span>
              </>
            ) : (
              <Link href="/activity">
                View ingestion runs <ArrowRight size={14} />
              </Link>
            )}
          </div>
        </div>
      </section>
      <div className="metrics">
        <Metric
          icon={<BookOpenText />}
          label="Indexed records"
          value={data.total}
        />
        <Metric
          icon={<Layers />}
          label="Research subjects"
          value={data.topics.length}
        />
        <Metric
          icon={<Radio />}
          label="Latest run"
          value={data.latest_run?.status ?? "Awaiting data"}
        />
      </div>
      <div className="overview-grid">
        <section className="panel">
          <div className="section-head">
            <h2>Research feed</h2>
            <Link className="text-link" href="/search">
              View index <ArrowRight size={14} />
            </Link>
          </div>
          {rest.length ? (
            <PaperList papers={rest} />
          ) : lead ? (
            <PaperList papers={[lead]} />
          ) : (
            <Empty />
          )}
        </section>
        <div className="side-panels">
          <Coverage topics={data.topics} total={data.total} />
          <section className="panel source">
            <div className="section-head">
              <h2>Data sources</h2>
              <Rss size={16} />
            </div>
            <dl>
              {(["arxiv", "github", "rss"] as const).map((source) => (
                <div key={source}>
                  <dt>{sourceName[source]}</dt>
                  <dd>{data.sources[source] ?? 0}</dd>
                </div>
              ))}
            </dl>
            <Link className="text-link" href="/activity">
              Ingestion history <ArrowRight size={14} />
            </Link>
          </section>
        </div>
      </div>
    </>
  );
}
function Metric({
  icon,
  label,
  value,
}: {
  icon: React.ReactNode;
  label: string;
  value: number | string;
}) {
  return (
    <div className="metric">
      <span className="metric-icon">{icon}</span>
      <div>
        <small>{label}</small>
        <strong className={typeof value === "string" ? "word" : ""}>
          {value}
        </strong>
      </div>
    </div>
  );
}
