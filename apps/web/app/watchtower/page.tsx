import Link from "next/link";
import { Radar, ChevronRight } from "lucide-react";
import { read } from "@/lib/api";
import { isOwner } from "@/lib/access";
import { getUI, getLocale } from "@/lib/ui";
import { type Watch, schedule, japanTime } from "@/lib/watchtower";
import { WatchForm } from "@/components/watch-form";
export default async function Watchtower() {
  const owner = await isOwner(),
    t = await getUI(),
    locale = await getLocale();
  const watches = await read<Watch[]>("watchtower?public_only=" + !owner);
  return (
    <>
      <div className="eyebrow">
        <span className="line" />
        {t("Recurring research")}
      </div>
      <div className="heading">
        <h1>{t("Watchtower")}</h1>
        <Radar size={26} />
      </div>
      <p className="subnote">
        {t("Follow new records and source revisions across scheduled reports.")}
      </p>
      <div className="watch-cards">
        {watches.map((w) => (
          <Link
            className="panel watch-card"
            key={w.id}
            href={"/watchtower/" + w.id}
          >
            <div className="meta">
              <span className="tag">{t(w.active ? "Tracking" : "Paused")}</span>
              {schedule(w, t)}
            </div>
            <h2>{w.name}</h2>
            <p>{w.settings.keywords.join(" · ")}</p>
            <div className="meta">
              {w.active && (
                <span>
                  {t("Next update")} · {japanTime(w.next_run, locale)}
                </span>
              )}
              <ChevronRight size={15} />
            </div>
          </Link>
        ))}
      </div>
      {!watches.length && (
        <p className="panel article-body">
          {t(
            owner
              ? "Create a topic to start the first report."
              : "Published topics will appear here.",
          )}
        </p>
      )}
      {owner && (
        <details
          className="panel article-body watch-edit"
          open={!watches.length}
        >
          <summary>{t("Create tracking topic")}</summary>
          <WatchForm />
        </details>
      )}
    </>
  );
}
