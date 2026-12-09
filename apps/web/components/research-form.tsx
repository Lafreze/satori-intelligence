"use client";
import { useActionState, useState } from "react";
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
  const [error, submit, pending] = useActionState(submitResearch, "");
  const [method, setMethod] = useState(
    previous?.settings.synthesis && model ? "model" : "excerpts",
  );
  return (
    <form action={submit} className="panel article-body bookmark-form">
      <input type="hidden" name="request_key" value={requestKey} />
      <label>
        Research question
        <textarea
          name="question"
          required
          minLength={3}
          maxLength={500}
          rows={2}
          defaultValue={previous?.question}
          placeholder="Which memory retrieval methods are being studied for long-running agents?"
        />
      </label>
      <div className="research-options">
        <label>
          Source
          <select name="source" defaultValue={previous?.settings.source ?? ""}>
            <option value="">All indexed sources</option>
            <option value="arxiv">arXiv papers</option>
            <option value="github">GitHub repositories</option>
            <option value="rss">Industry updates</option>
          </select>
        </label>
        <label>
          Evidence limit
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
          Published from
          <input
            type="date"
            name="since"
            defaultValue={previous?.settings.since ?? ""}
          />
        </label>
        <label>
          Published through
          <input
            type="date"
            name="until"
            defaultValue={previous?.settings.until ?? ""}
          />
        </label>
      </div>
      {model && (
        <div className="research-options">
          <label>
            Report method
            <select
              name="method"
              value={method}
              onChange={(e) => setMethod(e.target.value)}
            >
              <option value="excerpts">Source excerpts</option>
              <option value="model">Model-assisted synthesis</option>
            </select>
          </label>
          {method === "model" && (
            <label>
              Findings language
              <select
                name="language"
                defaultValue={previous?.settings.language ?? "English"}
              >
                <option>English</option>
                <option>Chinese</option>
                <option>Japanese</option>
              </select>
            </label>
          )}
        </div>
      )}
      {method === "model" && (
        <label>
          Output token budget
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
          The configured model ({model}) receives the question and selected
          excerpts.
        </p>
      )}
      <div>
        <Button disabled={pending}>
          {pending ? "Submitting…" : "Start research"}
        </Button>
      </div>
      {error && <p role="alert">{error}</p>}
    </form>
  );
}
