"use client";
import { useUI, LanguageContext } from "@/components/language";
import { useActionState, useContext, useState } from "react";
import { Button } from "@/components/ui/button";
import { submitResearch } from "@/app/research/actions";
import type { Project } from "@/lib/research";
export function ResearchForm({
  requestKey,
  model,
  previous,
}: {
  requestKey: string;
  model: string | null;
  previous?: Project;
}) {
  const tr = useUI();
  const locale = useContext(LanguageContext);
  const [error, submit, pending] = useActionState(submitResearch, "");
  const [method, setMethod] = useState(
    previous?.settings.synthesis && model ? "model" : "excerpts",
  );
  return (
    <form action={submit} className="panel article-body bookmark-form">
      <input type="hidden" name="request_key" value={requestKey} />
      <label>
        {tr("Research question")}{" "}
        <textarea
          name="question"
          required
          minLength={3}
          maxLength={500}
          rows={2}
          defaultValue={previous?.question}
          placeholder={tr(
            "Which memory retrieval methods are being studied for long-running agents?",
          )}
        />
      </label>
      <div className="research-options">
        <label>
          {tr("Source")}{" "}
          <select name="source" defaultValue={previous?.settings.source ?? ""}>
            <option value="">{tr("All indexed sources")}</option>
            <option value="arxiv">{tr("arXiv papers")}</option>
            <option value="github">{tr("GitHub repositories")}</option>
            <option value="rss">{tr("Industry updates")}</option>
          </select>
        </label>
        <label>
          {tr("Evidence limit")}{" "}
          <input
            type="number"
            name="max_sources"
            min={1}
            max={8}
            defaultValue={previous?.settings.max_sources ?? 5}
            required
          />
        </label>
        <label>
          {tr("Published from")}{" "}
          <input
            type="date"
            name="since"
            defaultValue={previous?.settings.since ?? ""}
          />
        </label>
        <label>
          {tr("Published through")}{" "}
          <input
            type="date"
            name="until"
            defaultValue={previous?.settings.until ?? ""}
          />
        </label>
      </div>
      <details open={previous?.settings.include_context || undefined}>
        <summary>{tr("Attach an experiment comparison")}</summary>
        <div className="research-options">
          {[
            [
              "paper_a",
              "Paper A",
              "2405.04434v1",
              previous?.settings.comparison?.left,
            ],
            [
              "paper_b",
              "Paper B",
              "2412.19437v1",
              previous?.settings.comparison?.right,
            ],
          ].map(([name, label, example, current]) => (
            <label key={name}>
              {tr(label!)} · arXiv
              <input
                name={name}
                maxLength={60}
                placeholder={example}
                defaultValue={current}
              />
            </label>
          ))}
        </div>
      </details>
      {model && (
        <div className="research-options">
          <label>
            {tr("Report method")}{" "}
            <select
              name="method"
              value={method}
              onChange={(e) => setMethod(e.target.value)}
            >
              <option value="excerpts">{tr("Source excerpts")}</option>
              <option value="model">{tr("Model-assisted synthesis")}</option>
            </select>
          </label>
          {method === "model" && (
            <label>
              {tr("Findings language")}{" "}
              <select
                name="language"
                defaultValue={
                  previous?.settings.language ??
                  { en: "English", zh: "Chinese", ja: "Japanese" }[locale]
                }
              >
                <option value="English">{tr("English")}</option>
                <option value="Chinese">{tr("Chinese")}</option>
                <option value="Japanese">{tr("Japanese")}</option>
              </select>
            </label>
          )}
        </div>
      )}
      {method === "model" && (
        <label>
          {tr("Output token budget")}{" "}
          <input
            name="budget"
            type="number"
            required
            min={128}
            max={1600}
            defaultValue={previous?.settings.max_output_tokens ?? 700}
          />
        </label>
      )}
      {method === "model" && (
        <p className="subnote">
          {tr("The configured model (")}
          {model}
          {tr(") receives the question and selected excerpts.")}{" "}
        </p>
      )}
      <div>
        <Button disabled={pending}>
          {pending ? tr("Submitting…") : tr("Start research")}
        </Button>
      </div>
      {error && <p role="alert">{tr(error)}</p>}
    </form>
  );
}
