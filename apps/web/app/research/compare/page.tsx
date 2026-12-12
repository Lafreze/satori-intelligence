import {
  Evidence,
  Assessment,
  type Side,
  type Comparison,
} from "@/components/experiment-evidence";
import { isOwner } from "@/lib/access";
import { AuditForm } from "@/components/experiment-audit-form";
import type { Project } from "@/lib/research";
import { randomUUID } from "node:crypto";
import Link from "next/link";
import { getUI } from "@/lib/ui";
import { read, type Feed } from "@/lib/api";

const examples = ["2405.04434v1", "2412.19437v1"];
const path = "/research/compare";
type T = (s: string) => string;
type Options = Record<string, string | undefined>;
const errors: Record<string, string> = {
  invalid: "Enter a versioned arXiv ID for each paper.",
  same: "Choose two distinct papers.",
  unavailable: "The versioned HTML source could not be retrieved.",
  too_large: "The HTML source exceeds the extraction limit.",
  busy: "Source requests are busy. Try again shortly.",
};
function args(o: Options) {
  return new URLSearchParams(
    Object.entries(o).filter(
      (v): v is [string, string] => typeof v[1] === "string",
    ),
  ).toString();
}
function version(v: string) {
  return v
    .trim()
    .replace(/^(?:arXiv:\s*|https?:\/\/arxiv\.org\/(?:abs|html)\/)/i, "");
}
function Fields({ side, id, t }: { side: Side; id: string; t: T }) {
  if (!side.options.length) return null;
  const selectors: [string, string, string, string[][]][] = [
    [
      "t",
      "Source table",
      side.selected,
      side.options.map((o) => [o.anchor, o.caption || o.anchor]),
    ],
    ["m", "Evaluated method", side.method, side.methods.map((m) => [m, m])],
    [
      "b",
      "Comparison baseline",
      side.reference,
      [
        ["", t("No baseline selected")],
        ...side.methods.filter((m) => m !== side.method).map((m) => [m, m]),
      ],
    ],
  ];
  return (
    <fieldset>
      <legend>
        {t(id === "l" ? "Paper A" : "Paper B")} · {side.paper.version}
      </legend>
      {selectors.map(([suffix, title, selected, choices]) => (
        <label key={suffix}>
          {t(title)}
          <select name={id + suffix} defaultValue={selected}>
            {choices.map(([value, text]) => (
              <option key={value} value={value}>
                {text}
              </option>
            ))}
          </select>
        </label>
      ))}
    </fieldset>
  );
}
export async function generateMetadata() {
  return { title: (await getUI())("Paper experiment comparison") };
}
export default async function Page({
  searchParams,
}: {
  searchParams: Promise<Options>;
}) {
  const t = await getUI(),
    p = await searchParams;
  const input = (v: unknown, fallback = "") =>
    typeof v === "string" ? v.slice(0, 200) : fallback;
  const example = p.left === undefined && p.right === undefined;
  const left = version(input(p.left, example ? examples[0] : "")),
    right = version(input(p.right, example ? examples[1] : ""));
  // Keep two-paper permalinks usable. Discovery and one-sided links only prepare the form.
  const draft = !left || !right || p.draft === "1" || p.find !== undefined;
  const config: Options = {
    left,
    right,
    ...(p.full === "1" ? { full: "1" } : {}),
  };
  for (const key of ["lt", "rt", "lm", "rm", "lb", "rb"])
    if (p[key] !== undefined) config[key] = input(p[key]);
  if (config.lb === undefined && left === examples[0])
    config.lb = "DeepSeek 67B";
  if (config.rb === undefined && right === examples[1])
    config.rb = "DeepSeek-V2 Base";
  const owner = await isOwner();
  const previous =
    owner && typeof p.from === "string" && /^\d{1,10}$/.test(p.from)
      ? await read<Project>("research/" + p.from)
      : null;
  const term = input(p.find).trim();
  const [data, hits] = await Promise.all([
    draft
      ? null
      : read<Comparison>("experiments/compare?" + args(config), 25000),
    term
      ? read<Feed>(
          "documents?source=arxiv&page_size=8&q=" + encodeURIComponent(term),
        )
      : null,
  ]);
  return (
    <>
      <div className="eyebrow">{t("Research workspace")}</div>
      <div className="heading">
        <h1>{t("Paper experiment comparison")}</h1>
      </div>
      <form
        key={JSON.stringify([left, right])}
        className="panel article-body bookmark-form"
        action={path}
      >
        <div className="research-options experiment-pair">
          {[
            [left, "left", "Paper A"],
            [right, "right", "Paper B"],
          ].map(([v, k, label]) => (
            <label key={k}>
              {t(label)} · arXiv
              <input
                name={k}
                required
                maxLength={120}
                defaultValue={v}
                placeholder="2405.04434v1"
              />
            </label>
          ))}
        </div>
        <button className="range">{t("Compare papers")}</button>
      </form>
      <details open={!!term} className="panel article-body">
        <summary>{t("Find an indexed paper by title")}</summary>
        <form className="filters" action={path}>
          <input type="hidden" name="left" value={left} />
          <input type="hidden" name="right" value={right} />
          <input
            type="search"
            aria-label={t("Paper title")}
            name="find"
            required
            maxLength={200}
            defaultValue={term}
          />
          <button className="range">{t("Search")}</button>
        </form>
        {hits?.items.map((h) => (
          <p key={h.id}>
            {h.title} ·{" "}
            {["left", "right"].map((k) => (
              <Link
                className="text-link"
                key={k}
                prefetch={false}
                href={
                  path +
                  "?" +
                  args({
                    left,
                    right,
                    draft: "1",
                    [k]: h.external_id + "v" + h.version,
                  })
                }
              >
                {t(k === "left" ? "Use as A" : "Use as B")}　
              </Link>
            ))}
          </p>
        ))}
        {hits && !hits.total && <p>{t("No matching papers.")}</p>}
      </details>
      {!data ? null : data.error ? (
        <p role="alert">{t(errors[data.error])}</p>
      ) : (
        <>
          {p.full !== "1" &&
            [left, right].some((v) => examples.includes(v)) && (
              <p className="subnote">
                {t(
                  "These example papers open with selected results from a pinned source table.",
                )}{" "}
                <Link
                  className="text-link"
                  prefetch={false}
                  rel="nofollow"
                  href={path + "?" + args({ ...config, full: "1" })}
                >
                  {t("Load all supported tables")} →
                </Link>
              </p>
            )}
          <div className="experiment-head">
            {[data.left, data.right].map((s, i) => (
              <section className="panel article-body" key={i}>
                <div className="eyebrow">{t(i ? "Paper B" : "Paper A")}</div>
                <h2>{s.paper.title ?? (i ? right : left)}</h2>
                <a
                  className="text-link"
                  target="_blank"
                  rel="noreferrer"
                  href={
                    s.paper.url || "https://arxiv.org/abs/" + (i ? right : left)
                  }
                >
                  {t("Original source")} · {i ? right : left} ↗
                </a>
                {s.paper.sha256 && (
                  <details>
                    <summary>{t("Source fingerprint")}</summary>
                    <code>{s.paper.sha256}</code>
                  </details>
                )}
                {!s.options.length && (
                  <p>
                    {t(
                      s.paper.error
                        ? errors[s.paper.error]
                        : "No supported numeric experiment table was found in this HTML version.",
                    )}
                  </p>
                )}
              </section>
            ))}
          </div>
          {(data.left.options.length > 0 || data.right.options.length > 0) && (
            <form className="panel article-body bookmark-form" action={path}>
              {p.full === "1" && <input type="hidden" name="full" value="1" />}
              <input type="hidden" name="left" value={left} />
              <input type="hidden" name="right" value={right} />
              <div className="experiment-head">
                <Fields side={data.left} id="l" t={t} />
                <Fields side={data.right} id="r" t={t} />
              </div>
              <button className="range">{t("Update comparison")}</button>
            </form>
          )}
          {data.rows.length > 0 &&
            (owner ? (
              <AuditForm
                requestKey={randomUUID()}
                previous={previous?.settings.comparison?.assertion}
                title={previous?.question}
                selection={{
                  left,
                  right,
                  lt: data.left.selected,
                  rt: data.right.selected,
                  lm: data.left.method,
                  rm: data.right.method,
                  lb: data.left.reference,
                  rb: data.right.reference,
                  full: config.full || "",
                }}
                datasets={Array.from(new Set(data.rows.map((r) => r.dataset)))}
              />
            ) : (
              <Link className="text-link" href="/admin">
                {t("Sign in to save a verified report")}
              </Link>
            ))}
          {data.rows.length > 0 && (
            <section className="panel article-body">
              <h2>{t("Reported experimental results")}</h2>
              {data.left.reference &&
                data.right.reference &&
                data.left.reference !== data.right.reference && (
                  <p>
                    {t(
                      "Different baselines are selected. Gains over these baselines cannot be compared directly.",
                    )}
                  </p>
                )}
              <div className="experiment-scroll">
                <table className="experiment-results">
                  <thead>
                    <tr>
                      <th>{t("Dataset")}</th>
                      <th>
                        {t("Paper A")} · {data.left.method}
                      </th>
                      <th>
                        {t("Paper B")} · {data.right.method}
                      </th>
                      <th>{t("Comparability")}</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.rows.map((row, index) => (
                      <tr key={row.dataset + index}>
                        <th scope="row">{row.dataset}</th>
                        {(["left", "right"] as const).map((key) => (
                          <td key={key}>
                            {row[key].length
                              ? row[key].map((m, i) => (
                                  <Evidence
                                    key={i}
                                    m={m}
                                    side={data[key]}
                                    t={t}
                                  />
                                ))
                              : "—"}
                          </td>
                        ))}
                        <td>
                          <Assessment issues={row.issues} t={t} />
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
          )}
        </>
      )}
    </>
  );
}
