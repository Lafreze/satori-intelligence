import { getUI } from "@/lib/ui";
const criteria = [
  [
    "Reported results",
    /\b(?:outperform\w*|improv\w*|achiev\w*|reduc\w*|accuracy|%|results? show)\b/i,
  ],
  [
    "Comparison or baseline",
    /\b(?:baseline|compared (?:to|with)|ablation|outperform)\w*\b/i,
  ],
  [
    "Limitations",
    /\b(?:limitations?|limited by|fails? to|struggles? (?:to|with)|remains? challenging)\b/i,
  ],
] as const;
export async function PaperEvidence({ abstract }: { abstract: string }) {
  const t = await getUI();
  const sentences = abstract.split(/(?<=[.!?])\s+(?=[A-Z0-9])/u);
  const rows = criteria.map(([label, pattern]) => ({
    label,
    quote: sentences.find((s) => pattern.test(s)),
  }));
  if (!rows.some((r) => r.quote)) return null;
  return (
    <details className="panel article-body">
      <summary>{t("Evidence in the abstract")}</summary>
      <p className="subnote">
        {t("Matching sentences from the authors’ abstract.")}
      </p>
      {rows.map((r) => (
        <div key={r.label}>
          <h3>{t(r.label)}</h3>
          {r.quote ? (
            <blockquote>{r.quote}</blockquote>
          ) : (
            <p className="subnote">
              {t("No matching sentence in the abstract.")}
            </p>
          )}
        </div>
      ))}
    </details>
  );
}
