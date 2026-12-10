import {
  Evidence,
  Assessment,
  names,
  type Comparison,
} from "./experiment-evidence";
export function ExperimentAudit({
  data,
  t,
}: {
  data: Comparison;
  t: (v: string) => string;
}) {
  const sides = ["left", "right"] as const;
  const claim = data.assertion;
  return (
    <section className="panel article-body">
      <h2>{t("Experimental evidence audit")}</h2>
      <p className="subnote">
        {t(
          "Baseline scores refer to the selected reference method in each paper. Comparability is assessed separately from individual scores.",
        )}
      </p>
      <div className="experiment-head">
        {sides.map((k) => (
          <div key={k}>
            <strong>{t(k === "left" ? "Paper A" : "Paper B")}</strong>
            <p>
              <a className="text-link" href={data[k].paper.url}>
                {data[k].paper.title || data[k].paper.version} ·{" "}
                {data[k].paper.version} ↗
              </a>
            </p>
            {data[k].selection_error && (
              <p>{t("The saved selection is unavailable in this revision.")}</p>
            )}
            {data[k].original_sha256 && (
              <details>
                <summary>{t("Source fingerprint")}</summary>
                <code>{data[k].original_sha256}</code>
              </details>
            )}
          </div>
        ))}
      </div>
      {claim && (
        <div className="evidence">
          <h3>
            {t("Claim check")} · {claim.claim.dataset} ·{" "}
            {t(claim.claim.side === "left" ? "Paper A" : "Paper B")}
          </h3>
          <strong>{t(claim.status)}</strong>
          {claim.reason && <p>{t(claim.reason)}</p>}
          {claim.sources.map((u) => (
            <p key={u}>
              <a href={u}>{t("Original source")} ↗</a>
            </p>
          ))}
          {claim.checks.map((c, i) => (
            <p key={i}>
              <strong>
                {t(names[c.field] ?? c.field)} · {t(c.status)}
              </strong>
              <br />
              {t("Claimed")} · {c.expected}　{t("Reported")} ·{" "}
              <a href={c.source.url}>{c.reported || t("Not documented")} ↗</a>{" "}
              {c.reason && t(c.reason)}
            </p>
          ))}
        </div>
      )}
      {!data.rows.length && (
        <p>{t("No comparable source rows were recovered.")}</p>
      )}
      {!!data.rows.length && (
        <div className="experiment-scroll">
          <table className="experiment-results">
            <thead>
              <tr>
                <th>{t("Dataset")}</th>
                {sides.map((k) => (
                  <th key={k}>
                    {t(k === "left" ? "Paper A" : "Paper B")} · {data[k].method}
                  </th>
                ))}
                <th>{t("Comparability")}</th>
              </tr>
            </thead>
            <tbody>
              {data.rows.map((r, i) => (
                <tr key={i}>
                  <th scope="row">{r.dataset}</th>
                  {sides.map((k) => (
                    <td key={k}>
                      {r[k].length ? (
                        r[k].map((m, j) => (
                          <Evidence key={j} m={m} side={data[k]} t={t} />
                        ))
                      ) : (
                        <a href={data[k].paper.url}>{t("Not documented")} ↗</a>
                      )}
                    </td>
                  ))}
                  <td>
                    <strong>{t(r.verdict ?? "Insufficient evidence")}</strong>
                    <div>
                      <Assessment issues={r.issues} t={t} />
                    </div>
                    {r.discrepancies?.map(([a, b], j) => (
                      <p key={j}>
                        {t("Different reported scores for the same method")} ·{" "}
                        {a.method} · <a href={a.url}>{a.value}</a> /{" "}
                        <a href={b.url}>{b.value}</a>
                      </p>
                    ))}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
