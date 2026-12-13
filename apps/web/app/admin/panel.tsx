"use client";

import { useActionState, useContext, useState } from "react";
import Link from "next/link";
import { WatchRefresh } from "@/components/watch-refresh";
import {
  ArrowUpRight,
  CalendarClock,
  Database,
  Play,
  History,
} from "lucide-react";
import { LanguageContext, useUI } from "@/components/language";
import { Button } from "@/components/ui/button";
import { requestCollection, saveSchedule } from "./actions";

export type Collection = {
  settings: { cadence: string; weekday: number; clock: string };
  next_run: string | null;
  batch: number;
  status: string;
  trigger: "manual" | "scheduled" | null;
  started_at: string | null;
  finished_at: string | null;
  result: {
    total: number;
    issues: number;
    applied: number;
    unchanged: number;
  } | null;
};

const weekdays = [
  "Monday",
  "Tuesday",
  "Wednesday",
  "Thursday",
  "Friday",
  "Saturday",
  "Sunday",
];

export function CollectionPanel({ state }: { state: Collection }) {
  const t = useUI();
  const locale = useContext(LanguageContext);
  const [saved, save, saving] = useActionState(saveSchedule, "");
  const [requested, run, submitting] = useActionState(requestCollection, "");
  const [draft, setDraft] = useState(state.settings);
  const { status, result, settings } = state;
  const busy = status === "queued" || status === "running";
  const changed =
    draft.cadence !== settings.cadence ||
    draft.weekday !== settings.weekday ||
    draft.clock !== settings.clock;
  const stamp = (date: string) =>
    new Intl.DateTimeFormat(locale, {
      timeZone: "Asia/Tokyo",
      month: "short",
      day: "numeric",
      weekday: "short",
      hour: "2-digit",
      minute: "2-digit",
      hourCycle: "h23",
    }).format(new Date(date)) + " JST";
  const error = t("Could not confirm the change. Refresh and try again.");
  return (
    <div className="collection-grid">
      <WatchRefresh due={state.next_run} pending={busy} />
      <section className="panel collection-card">
        <h2>
          <CalendarClock size={19} />
          {t("Automatic collection")}
        </h2>
        <div className="collection-next">
          <small>{t("Next collection")}</small>
          <strong>
            {state.next_run ? stamp(state.next_run) : t("Manual only")}
          </strong>
        </div>
        <form
          action={save}
          className="collection-form"
          onReset={(event) => event.preventDefault()}
        >
          <label>
            {t("Frequency")}
            <select
              name="cadence"
              value={draft.cadence}
              onChange={(e) => setDraft({ ...draft, cadence: e.target.value })}
            >
              <option value="weekly">{t("Weekly")}</option>
              <option value="daily">{t("Daily")}</option>
              <option value="manual">{t("Manual only")}</option>
            </select>
          </label>
          {draft.cadence === "weekly" ? (
            <label>
              {t("Day of week")}
              <select
                name="weekday"
                value={draft.weekday}
                onChange={(e) =>
                  setDraft({ ...draft, weekday: Number(e.target.value) })
                }
              >
                {weekdays.map((day, i) => (
                  <option key={day} value={i}>
                    {t(day)}
                  </option>
                ))}
              </select>
            </label>
          ) : (
            <input name="weekday" type="hidden" value={draft.weekday} />
          )}
          {draft.cadence !== "manual" ? (
            <label>
              {t("Japan time (JST)")}
              <input
                required
                type="time"
                name="clock"
                value={draft.clock}
                onChange={(e) => setDraft({ ...draft, clock: e.target.value })}
              />
            </label>
          ) : (
            <input
              type="hidden"
              name="clock"
              value={draft.clock || settings.clock}
            />
          )}
          <div className="collection-actions">
            <Button variant="outline" disabled={saving || !changed}>
              {t("Save schedule")}
            </Button>
            <span role="status">
              {saved === "error"
                ? error
                : saved === "saved" && !changed
                  ? t("Schedule saved")
                  : ""}
            </span>
          </div>
        </form>
      </section>
      <section className="panel collection-card">
        <h2>
          <Database size={19} />
          {t("Manual collection")}
        </h2>
        <p>
          {t(
            "Refresh arXiv, GitHub, official blogs and the catalog. The next scheduled time stays the same.",
          )}
        </p>
        <form action={run}>
          <input type="hidden" name="batch" value={state.batch} />
          <Button disabled={busy || submitting}>
            <Play size={15} />
            {t(busy ? status : "Run now")}
          </Button>
          {requested === "error" && <p role="alert">{error}</p>}
          {requested === "stale" && (
            <p role="status">{t("Another run was already submitted.")}</p>
          )}
        </form>
        <div className="collection-history" aria-live="polite">
          <div>
            <h3>
              <History size={16} />
              {t("Latest batch")}
            </h3>
            {status !== "idle" && (
              <span className="collection-badge" data-status={status}>
                {t(status)}
              </span>
            )}
          </div>
          {state.trigger ? (
            <p>
              {t(
                state.trigger === "manual"
                  ? "Manual collection"
                  : "Automatic collection",
              )}{" "}
              {state.started_at && " · " + stamp(state.started_at)}
            </p>
          ) : (
            <p>{t("No batches since scheduling was enabled.")}</p>
          )}
          {result && (
            <dl>
              <div>
                <dt>{t("New or updated")}</dt>
                <dd>{result.applied.toLocaleString(locale)}</dd>
              </div>
              <div>
                <dt>{t("Unchanged")}</dt>
                <dd>{result.unchanged.toLocaleString(locale)}</dd>
              </div>
              <div>
                <dt>{t("Runs with issues")}</dt>
                <dd>
                  {result.issues} / {result.total}
                </dd>
              </div>
            </dl>
          )}
        </div>
        <Link className="text-link" href="/activity">
          {t("View ingestion runs")}
          <ArrowUpRight size={14} />
        </Link>
      </section>
    </div>
  );
}
