import type { Source } from "./api";

export type Technology = { slug: string; label: string };
export type Trend = Technology & {
  series: number[];
  current: number;
  previous: number;
  share_change: number | null;
  sources: Partial<Record<Source, number>>;
};
export type TrendReport = {
  start: string;
  since: string;
  until: string;
  current: number;
  previous: number;
  topics: Trend[];
  publishers: {
    publisher: string;
    topic: string;
    current: number;
    previous: number;
  }[];
  repositories: {
    id: number;
    title: string;
    first_at: string;
    last_at: string;
    first_stars: number;
    last_stars: number;
    observations: number;
  }[];
};
export type GraphRecord = {
  id: number;
  title: string;
  source: Source;
  url: string;
  run_id: number;
  checksum: string;
  version: number;
};
export type GraphEdge = {
  kind: string;
  label: string;
  topic?: string;
  relation: string;
  field: string;
  quote: string;
  record: GraphRecord;
  target?: string;
  target_document?: number;
  evidence_url?: string;
  evidence_checksum?: string;
  evidence_date?: string;
};
export type Graph = {
  focus: { kind: string; label: string; topic?: string };
  total: number;
  choices: (Technology & { count: number })[];
  edges: GraphEdge[];
};
export function queryPath(
  path: string,
  values: Record<string, string | undefined>,
) {
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(values))
    if (value) params.set(key, value);
  return params.size ? path + "?" + params : path;
}
export function sourceFilter(value?: string): Source | undefined {
  return value === "arxiv" || value === "github" || value === "rss"
    ? value
    : undefined;
}
