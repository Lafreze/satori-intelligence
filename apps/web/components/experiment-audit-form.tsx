"use client";
import { useActionState } from "react";
import { saveComparison } from "@/app/research/actions";
import { useUI } from "./language";
export function AuditForm({
  requestKey,
  selection,
  datasets,
  previous,
  title,
}: {
  requestKey: string;
  selection: Record<string, string>;
  datasets: string[];
  previous?: Record<string, string>;
  title?: string;
}) {
  const t = useUI();
  const [error, action, pending] = useActionState(saveComparison, "");
  return (
    <form className="panel article-body bookmark-form" action={action}>
      <h2>{t("Save to Research")}</h2>
      {Object.entries({ ...selection, request_key: requestKey }).map(
        ([k, v]) => (
          <input key={k} type="hidden" name={k} value={v} />
        ),
      )}
      <label>
        {t("Report title")}
        <input
          name="question"
          required
          minLength={3}
          maxLength={500}
          defaultValue={
            title ||
            t("Experimental evidence audit") +
              " · " +
              selection.left +
              " / " +
              selection.right
          }
        />
      </label>
      <details open={!!previous || undefined}>
        <summary>{t("Check a specific claim (optional)")}</summary>
        <div className="research-options">
          <label>
            {t("Dataset")}
            <select name="dataset" defaultValue={previous?.dataset}>
              {datasets.map((d) => (
                <option key={d}>{d}</option>
              ))}
            </select>
          </label>
          <label>
            {t("Source paper")}
            <select name="side" defaultValue={previous?.side}>
              <option value="left">{t("Paper A")}</option>
              <option value="right">{t("Paper B")}</option>
            </select>
          </label>
          {[
            ["value", "Expected score"],
            ["metric", "Metric"],
            ["baseline", "Comparison baseline"],
            ["baseline_value", "Baseline score"],
          ].map(([name, label]) => (
            <label key={name}>
              {t(label)}
              <input
                name={name}
                defaultValue={previous?.[name]}
                maxLength={200}
              />
            </label>
          ))}
          <label>
            {t("Experimental condition")}
            <select name="condition" defaultValue={previous?.condition}>
              <option value="">—</option>
              {Object.entries({
                shots: "Shots",
                protocol: "Evaluation protocol",
                split: "Dataset split",
                version: "Dataset version",
                configuration: "Configuration",
                temperature: "Temperature",
                hardware: "Hardware",
                seed: "Random seed",
                samples: "Sample size",
              }).map(([k, v]) => (
                <option key={k} value={k}>
                  {t(v)}
                </option>
              ))}
            </select>
          </label>
          <label>
            {t("Expected condition value")}
            <input
              defaultValue={previous?.expected}
              name="expected"
              maxLength={200}
            />
          </label>
        </div>
      </details>
      {error && <p role="alert">{t(error)}</p>}
      <button className="range" disabled={pending}>
        {t("Create verified report")}
      </button>
    </form>
  );
}
