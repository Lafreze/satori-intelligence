export type Artifact = {
  url: string;
  kind: string;
  label: string;
  document_id: number | null;
};
export type Receipt = {
  subject: string;
  relation: string;
  object: string;
  source: string;
  locator: string;
  quote: string;
  revision: string;
  checksum: string;
  source_date: string;
  date_basis: string;
  observed_at: string;
};
export type Development = {
  key: string;
  kind: string;
  paper: string;
  paper_title: string;
  document_id: number;
  target: string;
  target_title: string;
  date: string;
  evidence: Receipt[];
};
export type Neighborhood = {
  node: Artifact | null;
  total: number;
  edges: { id: number; peer: Artifact; outgoing: boolean; evidence: Receipt }[];
};
export const artifactPath = (url: string) =>
  "/graph?artifact=" + encodeURIComponent(url);
export const kindLabel: Record<string, string> = {
  paper: "Paper",
  repository: "Repository",
  model: "Model",
  dataset: "Dataset",
  release: "Release",
  article: "Industry article",
};
export const inverse: Record<string, string> = {
  "Hub links model": "Linked from paper",
  "Hub links dataset": "Linked from paper",
  "Code available at": "Provides code for",
  "Links to repository": "Repository linked from",
  "Links to model": "Model linked from",
  "Links to dataset": "Dataset linked from",
  "References paper": "Referenced by",
  "Card references paper": "Referenced by card",
  "Card lists dataset": "Listed by card",
  "Based on model": "Base model for",
  "Published release": "Released by",
  "Reports reproduction of": "Reproduction reported by",
};
