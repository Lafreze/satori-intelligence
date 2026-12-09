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
  method: string;
  model: string | null;
  encoder: string;
  prompt_version: string | null;
  usage: Record<string, number>;
  indexed: number;
  eligible: number;
  limitations: string[];
  findings: { text: string; citations: number[] }[];
  evidence: {
    number: number;
    title: string;
    document_id: number;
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
