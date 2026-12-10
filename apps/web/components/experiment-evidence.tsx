type T = (s: string) => string;
export type Measurement = {
  dataset: string;
  method: string;
  metric: string;
  unit: string;
  value: string;
  anchor: string;
  row: number;
  col: number;
  label: string;
  conditions: Record<string, string>;
  condition_anchors?: Record<string, string>;
  verification?: {
    status: string;
    reason: string;
    changes: { field: string; expected: string; reported: string }[];
  };
  baseline?: Measurement | null;
};
export type Side = {
  paper: {
    title?: string;
    version?: string;
    url?: string;
    sha256?: string;
    error?: string;
  };
  original_sha256?: string;
  selection_error?: boolean;
  options: { anchor: string; caption: string }[];
  methods: string[];
  selected: string;
  method: string;
  reference: string;
};
export type Comparison = {
  error?: string;
  left: Side;
  right: Side;
  assertion?: {
    status: string;
    reason?: string;
    sources: string[];
    claim: { dataset: string; side: "left" | "right" };
    checks: {
      field: string;
      status: string;
      expected: string;
      reported: string;
      reason?: string;
      source: { url: string };
    }[];
  };
  rows: {
    verdict?: string;
    discrepancies?: { url: string; value: string; method: string }[][];
    dataset: string;
    left: Measurement[];
    right: Measurement[];
    issues: [string, string][];
  }[];
};
export const names: Record<string, string> = {
  baseline: "Comparison baseline",
  baseline_value: "Baseline score",
  value: "Score",
  selection: "Saved selection",
  method: "Evaluated method",
  dataset: "Dataset",
  paired_reference: "Comparison baseline",
  metric: "Metric",
  unit: "Score unit",
  split: "Dataset split",
  protocol: "Evaluation protocol",
  shots: "Shots",
  version: "Dataset version",
  configuration: "Configuration",
  seed: "Random seed",
  hardware: "Hardware",
  temperature: "Temperature",
  samples: "Sample size",
};
export function Evidence({ m, side, t }: { m: Measurement; side: Side; t: T }) {
  const source = (n: Measurement) =>
    side.paper.url + "#" + encodeURIComponent(n.anchor);
  return (
    <div className="measurement">
      <strong>
        <a href={source(m)} target="_blank" rel="noreferrer">
          {m.value}
          {m.unit && !m.value.endsWith(m.unit) ? " " + m.unit : ""} ↗
        </a>
      </strong>{" "}
      <span>{m.metric || t("Metric unspecified")}</span>
      <div className="subnote">
        {Object.entries(m.conditions).map(([k, v]) => (
          <span key={k}>
            {t(names[k] ?? k)} ·{" "}
            <a
              href={
                side.paper.url +
                "#" +
                encodeURIComponent(m.condition_anchors?.[k] ?? side.selected)
              }
              target="_blank"
              rel="noreferrer"
            >
              {v}
            </a>{" "}
          </span>
        ))}
      </div>
      {side.reference && (
        <div>
          {t("Comparison baseline")} · {side.reference}{" "}
          {m.baseline ? (
            <a href={source(m.baseline)} target="_blank" rel="noreferrer">
              {m.baseline.value} ↗
            </a>
          ) : (
            t("No unique matching value")
          )}
        </div>
      )}
      {[m, ...(m.baseline ? [m.baseline] : [])].map(
        (cell, i) =>
          cell.verification && (
            <div key={i} className="subnote">
              <a className="text-link" href={source(cell)}>
                {t(i ? "Baseline score" : "Score")} ·{" "}
                {t(cell.verification.status)}
              </a>{" "}
              · {t(cell.verification.reason)}
              {cell.verification.changes.map((change) => (
                <div key={change.field}>
                  {t(names[change.field] ?? change.field)} ·{" "}
                  {change.expected || "—"} → {change.reported || "—"}
                </div>
              ))}
            </div>
          ),
      )}
      <details>
        <summary>{t("Cell provenance")}</summary>
        <p>
          {m.label} · {m.method}
        </p>
        <a
          className="text-link"
          href={source(m)}
          target="_blank"
          rel="noreferrer"
        >
          {side.selected} · {t("Row")} {m.row} · {t("Column")} {m.col} ↗
        </a>
        {m.baseline && (
          <p>
            <a
              className="text-link"
              href={source(m.baseline)}
              target="_blank"
              rel="noreferrer"
            >
              {t("Comparison baseline")} · {t("Row")} {m.baseline.row} ·{" "}
              {t("Column")} {m.baseline.col} ↗
            </a>
          </p>
        )}
      </details>
    </div>
  );
}
export function Assessment({
  issues,
  t,
}: {
  issues: [string, string][];
  t: T;
}) {
  if (!issues.length) return <strong>{t("Reported conditions match")}</strong>;
  return (
    <>
      {issues.some(([code]) => code === "unpaired") && (
        <span>{t("No matching dataset row in the other selected table.")}</span>
      )}
      {issues.some(([code]) => code === "ambiguous") && (
        <span>
          {t(
            "Multiple results for this dataset. The experiments cannot be paired uniquely.",
          )}
        </span>
      )}
      {issues.some(([code]) => code === "different" || code === "missing") && (
        <strong>{t("Direct comparison unverified")}</strong>
      )}
      {["different", "missing"].map((code) => {
        const fields = issues
          .filter(([c]) => c === code)
          .map(([, k]) => t(names[k] ?? k));
        return (
          fields.length > 0 && (
            <div key={code}>
              {t(
                code === "different"
                  ? "Different"
                  : "Missing from one or both tables",
              )}{" "}
              · {fields.join(" / ")}
            </div>
          )
        );
      })}
    </>
  );
}
