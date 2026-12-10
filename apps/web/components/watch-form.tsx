"use client";
import { useActionState, useContext, useState } from "react";
import { Button } from "./ui/button";
import { LanguageContext, useUI } from "./language";
import { languageNames } from "@/lib/locale";
import { weekdays, type Watch } from "@/lib/watchtower";
import { saveWatch } from "@/app/watchtower/actions";
export function WatchForm({ watch }: { watch?: Watch }) {
  const t = useUI(),
    locale = useContext(LanguageContext),
    s = watch?.settings;
  const [message, submit, pending] = useActionState(
    saveWatch.bind(null, watch?.id ?? null),
    "",
  );
  const [cadence, setCadence] = useState(s?.cadence ?? "weekly");
  return (
    <form action={submit} className="bookmark-form">
      <label>
        {t("Topic name")}
        <input
          name="name"
          required
          maxLength={100}
          defaultValue={watch?.name}
        />
      </label>
      <label>
        {t("Keywords or phrases, separated by commas")}
        <input
          name="keywords"
          required
          defaultValue={s?.keywords.join(", ")}
          maxLength={1210}
          placeholder="agent memory, memory retrieval"
        />
      </label>
      <fieldset>
        <legend>{t("Data sources")}</legend>
        <div className="watch-controls">
          {(["arxiv", "github", "rss"] as const).map((v, i) => (
            <label className="watch-check" key={v}>
              <input
                type="checkbox"
                name="sources"
                value={v}
                defaultChecked={s ? s.sources.includes(v) : true}
              />
              {["arXiv", "GitHub", "Hugging Face Blog"][i]}
            </label>
          ))}
        </div>
      </fieldset>
      <label className="watch-check">
        <input type="checkbox" name="semantic" defaultChecked={s?.semantic} />
        {t("Include semantic matches")}
      </label>
      <div className="research-options">
        <label>
          {t("Similarity threshold")}
          <input
            type="number"
            name="threshold"
            step=".01"
            min=".45"
            max=".95"
            defaultValue={s?.threshold ?? 0.65}
            required
          />
        </label>
        <label>
          {t("Frequency")}
          <select
            name="cadence"
            value={cadence}
            onChange={(e) => setCadence(e.target.value as typeof cadence)}
          >
            <option value="daily">{t("Daily")}</option>
            <option value="weekly">{t("Weekly")}</option>
          </select>
        </label>
        <label hidden={cadence === "daily"}>
          {t("Day of week")}
          <select name="weekday" defaultValue={s?.weekday ?? 2}>
            {weekdays.map((d, i) => (
              <option key={d} value={i}>
                {t(d)}
              </option>
            ))}
          </select>
        </label>
        <label>
          {t("Run time (JST)")}
          <input
            type="time"
            name="clock"
            defaultValue={s?.clock ?? "12:00"}
            required
          />
        </label>
      </div>
      <div className="research-options">
        <label>
          {t("Report language")}
          <select name="language" defaultValue={s?.language ?? locale}>
            {Object.entries(languageNames).map(([k, v]) => (
              <option value={k} key={k}>
                {v}
              </option>
            ))}
          </select>
        </label>
        <label>
          {t("Report template")}
          <select name="template" defaultValue={s?.template ?? "brief"}>
            <option value="brief">{t("Source brief")}</option>
            <option value="changelog">{t("Change log")}</option>
          </select>
        </label>
        <label>
          {t("Records per report")}
          <input
            name="limit"
            type="number"
            min={1}
            max={30}
            defaultValue={s?.limit ?? 10}
            required
          />
        </label>
        <label>
          {t("Flag report at this many changes (0 disables)")}
          <input
            name="alert_min"
            type="number"
            min={0}
            max={30}
            defaultValue={s?.alert_min ?? 1}
            required
          />
        </label>
      </div>
      <label className="watch-check">
        <input
          type="checkbox"
          name="public"
          defaultChecked={watch?.public ?? false}
        />
        {t("Publish this topic and its report history")}
      </label>
      {message && <p role="alert">{t(message)}</p>}
      <div>
        <Button disabled={pending}>
          {t(watch ? "Save settings" : "Start tracking")}
        </Button>
      </div>
    </form>
  );
}
