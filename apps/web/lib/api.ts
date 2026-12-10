export type Source = "arxiv" | "github" | "rss";
export const sourceName: Record<Source, string> = {
  arxiv: "arXiv",
  github: "GitHub",
  rss: "Official blogs",
};
export type Paper = {
  source: Source;
  type: "paper" | "repository" | "article";
  attributes: Record<string, string | number | boolean | null>;
  saved: boolean;
  note: string | null;
  tags: string[] | null;
  id: number;
  external_id: string;
  version: number;
  title: string;
  abstract: string;
  authors: string[];
  topics: string[];
  primary_topic: string;
  canonical_url: string;
  published_at: string;
  updated_at: string;
  ingested_at: string;
  run_id: number;
  schema_version: number;
};
export type Run = {
  source: Source;
  id: number;
  status: string;
  started_at: string;
  finished_at: string | null;
  raw_sha256: string | null;
  applied: number;
  unchanged: number;
  request_url: string;
  errors: { stage: string; message: string; entry?: number }[];
};
export type Overview = {
  sources: Partial<Record<Source, number>>;
  total: number;
  topics: { name: string; count: number }[];
  latest_run: Run | null;
};
export type Feed = {
  items: Paper[];
  total: number;
  page: number;
  page_size: number;
};

import { isOwner } from "./access";
import { notFound } from "next/navigation";
export async function read<T>(path: string, timeoutMs = 8000): Promise<T> {
  if (
    /^(?:documents(?:[/?]|$)|search\/ranked\?)/.test(path) &&
    !(await isOwner())
  )
    path += (path.includes("?") ? "&" : "?") + "public_view=true";
  const base = process.env.API_BASE_URL || "http://127.0.0.1:8000";
  const response = await fetch(base + "/api/v1/" + path, {
    cache: "no-store",
    signal: AbortSignal.timeout(timeoutMs),
  });
  if (response.status === 404) notFound();
  if (!response.ok) throw new Error("Research index unavailable");
  return response.json() as Promise<T>;
}
export function date(value: string, long = false) {
  return new Intl.DateTimeFormat("en-US", {
    month: long ? "long" : "short",
    day: "numeric",
    year: "numeric",
    timeZone: "UTC",
  }).format(new Date(value));
}
const subjects: Record<string, string> = {
  "cs.AI": "Artificial intelligence",
  "cs.LG": "Machine learning",
  "cs.CL": "Computation and language",
  "cs.CV": "Computer vision",
  "cs.IR": "Information retrieval",
  "cs.RO": "Robotics",
  "cs.HC": "Human–computer interaction",
  "cs.MA": "Multiagent systems",
  "cs.SE": "Software engineering",
  "cs.CR": "Cryptography and security",
  "cs.SD": "Sound",
  "stat.ML": "Machine learning (statistics)",
};
export const subject = (code: string) => subjects[code] || code;

export const recordPath = (doc: Paper) =>
  (doc.source === "arxiv" ? "/papers/" : "/documents/") + doc.id;
export type Snapshot = {
  run_id: number;
  observed_at: string;
  stars: number;
  forks: number;
  open_issues: number;
};

export const publisherName = (doc: Paper) =>
  doc.source === "rss" ? doc.authors[0] : sourceName[doc.source];
