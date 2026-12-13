import { formatDate } from "@/lib/locale";
import { getUI, getLocale } from "@/lib/ui";
import { isOwner } from "@/lib/access";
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
import { OverviewSignals } from "@/components/trends";
import { Field } from "@/components/field";
import { Coverage, Empty, PaperList } from "@/components/papers";
import {
  read,
  sourceName,
  publisherName,
  recordPath,
  type Feed,
  type Overview,
} from "@/lib/api";

export default async function Dashboard() {
  const tr = await getUI();
  const locale = await getLocale();
  const owner = await isOwner();
  const [feed, data] = await Promise.all([
    read<Feed>("documents?page_size=6"),
    read<Overview>("overview"),
  ]);
  const [lead, ...rest] = feed.items;
  return (
    <>
      <div className="eyebrow">
        <span className="line" /> {tr("Research workspace")}{" "}
      </div>
      <div className="heading">
        <h1>{tr("Intelligence brief")}</h1>
        <span className="today">
          <CalendarDays size={14} />
          {formatDate(new Date().toISOString(), locale, true)} UTC
        </span>
      </div>
      <section className="feature">
        <Field />
        <div className="feature-copy">
          <div className="feature-kicker">
            <Telescope size={16} /> {tr("LATEST IN THE INDEX")}{" "}
          </div>
          <h2>{lead?.title ?? tr("Your research index starts here")}</h2>
          <div className="feature-footer">
            {lead ? (
              <>
                <Link href={recordPath(lead)}>
                  {lead.type === "paper" ? tr("Read paper") : tr("View record")}{" "}
                  <ArrowUpRight size={14} />
                </Link>
                <span>
                  {publisherName(lead)} · {lead.primary_topic}
                </span>
              </>
            ) : (
              <Link href={owner ? "/activity" : "/watchtower"}>
                {tr(owner ? "View ingestion runs" : "Watchtower")}{" "}
                <ArrowRight size={14} />
              </Link>
            )}
          </div>
        </div>
      </section>
      <div className="metrics">
        <Metric
          icon={<BookOpenText />}
          label={tr("Indexed records")}
          value={data.total}
        />
        <Metric
          icon={<Layers />}
          label={tr("Research subjects")}
          value={data.topics.length}
        />
        <Metric
          icon={<Radio />}
          label={tr("Latest run")}
          value={
            data.latest_run
              ? formatDate(data.latest_run.started_at, locale)
              : tr("Awaiting data")
          }
        />
      </div>
      <OverviewSignals />
      <div className="overview-grid">
        <section className="panel">
          <div className="section-head">
            <h2>{tr("Research feed")}</h2>
            <Link className="text-link" href="/search">
              {tr("View index")} <ArrowRight size={14} />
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
              <h2>{tr("Data sources")}</h2>
              <Rss size={16} />
            </div>
            <dl>
              {(["arxiv", "github", "rss"] as const).map((source) => (
                <div key={source}>
                  <dt>{tr(sourceName[source])}</dt>
                  <dd>{data.sources[source] ?? 0}</dd>
                </div>
              ))}
            </dl>
            <Link
              className="text-link"
              href={owner ? "/activity" : "/watchtower"}
            >
              {tr(owner ? "Ingestion history" : "Watchtower")}{" "}
              <ArrowRight size={14} />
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
          {typeof value === "number" ? value.toLocaleString("en-US") : value}
        </strong>
      </div>
    </div>
  );
}
