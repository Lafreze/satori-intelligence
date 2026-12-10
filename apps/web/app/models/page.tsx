import Link from "next/link";
import { artifactPath } from "@/lib/artifacts";
import { read } from "@/lib/api";
import { getUI, getLocale } from "@/lib/ui";
import { formatDate } from "@/lib/locale";
type Snapshot = {
  model_id: string;
  revision: string;
  observed_at: string;
  updated_at: string;
  task: string | null;
  license: string | null;
  library: string | null;
  checksum: string;
};
export async function generateMetadata() {
  const t = await getUI();
  return { title: t("Model catalog") };
}
export default async function Models() {
  const [t, locale, rows] = await Promise.all([
    getUI(),
    getLocale(),
    read<Snapshot[]>("insights/models"),
  ]);
  const groups = new Map<string, Snapshot[]>();
  for (const row of rows) {
    const history = groups.get(row.model_id) ?? [];
    history.push(row);
    groups.set(row.model_id, history);
  }
  return (
    <>
      <div className="eyebrow">Hugging Face Hub</div>
      <div className="heading">
        <h1>{t("Model catalog")}</h1>
      </div>
      <p className="subnote">
        {t(
          "Tracked public model cards and revisions observed by the collector.",
        )}
      </p>
      <div className="catalog-grid">
        {Array.from(groups, ([id, history]) => {
          const m = history[0];
          return (
            <article className="panel article-body model-card" key={id}>
              <div className="eyebrow">{id.split("/")[0]}</div>
              <h2>
                <a
                  href={"https://huggingface.co/" + id + "/tree/" + m.revision}
                  target="_blank"
                  rel="noreferrer"
                >
                  {id.split("/")[1]} ↗
                </a>
              </h2>
              <dl>
                {[
                  ["Task", m.task],
                  ["License", m.license],
                  ["Library", m.library],
                  ["Source updated", formatDate(m.updated_at, locale)],
                ].map(([k, v]) => (
                  <div key={k}>
                    <dt>{t(k!)}</dt>
                    <dd>{v ?? "—"}</dd>
                  </div>
                ))}
              </dl>
              <Link
                className="text-link"
                href={artifactPath("https://huggingface.co/" + id)}
              >
                {t("Artifact relationships")} →
              </Link>
              <details>
                <summary>
                  {t("Observed revisions")} · {history.length}
                </summary>
                {history.map((s) => (
                  <p key={s.revision}>
                    <a
                      className="text-link"
                      href={
                        "https://huggingface.co/" + id + "/commit/" + s.revision
                      }
                    >
                      {s.revision.slice(0, 10)}
                    </a>{" "}
                    · {formatDate(s.observed_at, locale)}
                    <br />
                    <small>
                      SHA-256 · <code>{s.checksum}</code>
                    </small>
                  </p>
                ))}
              </details>
            </article>
          );
        })}
      </div>
      {!rows.length && <p>{t("Waiting for the first model refresh.")}</p>}
    </>
  );
}
