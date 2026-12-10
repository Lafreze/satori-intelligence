import type { Paper, Source } from "./api";
export type Ranking = {
  mode: string;
  model: string;
  eligible: number;
  indexed: number;
  hits: {
    document: Paper;
    lexical_rank: number | null;
    semantic_rank: number | null;
    similarity: number | null;
    score: number;
  }[];
};
export type Settings = {
  include_context?: boolean;
  comparison?: {
    left: string;
    right: string;
    lt: string;
    rt: string;
    lm: string;
    rm: string;
    lb: string;
    rb: string;
    full: boolean;
    assertion?: Record<string, string>;
  };
  source: Source | null;
  topic: string;
  since: string | null;
  until: string | null;
  max_sources: number;
  max_output_tokens: number;
  synthesis: boolean;
  language: string;
  model: string | null;
};
export type Project = {
  id: number;
  status: string;
  has_report: boolean;
  question: string;
  created_at: string;
  updated_at: string;
  settings: Settings;
};
export type ResearchEvent = {
  id: number;
  status: string;
  message: string;
  created_at: string;
};
export type Report = {
  comparison?: import("@/components/experiment-evidence").Comparison;
  finding_checks?: {
    status: string;
    reason: string;
    sources?: string[];
    details: string[];
  }[];
  method: string;
  model: string | null;
  encoder: string;
  prompt_version: string | null;
  usage: Record<string, number>;
  indexed: number;
  eligible: number;
  limitations: string[];
  table_evidence?: {
    number: number;
    url: string;
    quote: string;
    title: string;
  }[];
  findings: { text: string; citations: number[] }[];
  evidence: {
    number: number;
    title: string;
    document_id: number;
    external_id: string;
    source: Source;
    url: string;
    version: number;
    run_id: number;
    raw_sha256: string;
    field: string;
    start: number;
    end: number;
    quote: string;
    lexical_rank: number | null;
    semantic_rank: number | null;
  }[];
};
export const terminal = (state: string) =>
  [
    "Completed",
    "NeedsReview",
    "Failed",
    "BudgetExceeded",
    "Cancelled",
  ].includes(state);

export function evidenceUrl(e: Report["evidence"][number]) {
  return e.source === "arxiv" && e.version > 0
    ? "https://arxiv.org/abs/" + e.external_id + "v" + e.version
    : e.url;
}
