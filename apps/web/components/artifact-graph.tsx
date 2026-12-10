import Link from "next/link";
import { BookOpen, Boxes, Database, GitFork, Tag } from "lucide-react";
import { getUI, getLocale } from "@/lib/ui";
import { formatDate } from "@/lib/locale";
import { read } from "@/lib/api";
import {
  artifactPath,
  kindLabel,
  inverse,
  type Artifact,
  type Neighborhood,
  type Receipt,
} from "@/lib/artifacts";

export async function EvidenceReceipt({ e }: { e: Receipt }) {
  const [t, locale] = await Promise.all([getUI(), getLocale()]);
  return (
    <div className="artifact-proof">
      <blockquote>{e.quote}</blockquote>
      <a className="text-link" href={e.source} target="_blank" rel="noreferrer">
        {t("Original source")} ↗
      </a>
      <dl>
        <dt>{t("Evidence field")}</dt>
        <dd>{e.locator}</dd>
        <dt>{t("Revision")}</dt>
        <dd>{e.revision}</dd>
        <dt>
          {t(
            e.date_basis === "observation"
              ? "Observation date"
              : "Source updated",
          )}
        </dt>
        <dd>{formatDate(e.source_date, locale)} UTC</dd>
        <dt>{t("First observed")}</dt>
        <dd>{formatDate(e.observed_at, locale)} UTC</dd>
        <dt>SHA-256</dt>
        <dd>
          <code>{e.checksum}</code>
        </dd>
      </dl>
    </div>
  );
}
function Icon({ kind }: { kind: string }) {
  const I =
    {
      paper: BookOpen,
      model: Boxes,
      dataset: Database,
      repository: GitFork,
      release: Tag,
    }[kind] ?? Tag;
  return <I size={16} aria-hidden />;
}
function pages(
  path: string,
  page: number,
  total: number,
  t: (s: string) => string,
) {
  return (
    total > 12 && (
      <nav className="graph-pager">
        <span>
          {(page - 1) * 12 + 1}–{Math.min(total, page * 12)} / {total}
        </span>
        <div>
          {page > 1 && (
            <Link href={path + "&ap=" + (page - 1)}>{t("Previous")}</Link>
          )}
          {page * 12 < total && (
            <Link href={path + "&ap=" + (page + 1)}>{t("Next")}</Link>
          )}
        </div>
      </nav>
    )
  );
}
export async function ArtifactNode({
  url,
  doc,
  page = 1,
}: {
  url?: string;
  doc?: string;
  page?: number;
}) {
  const params = new URLSearchParams(url ? { url } : { document_id: doc! });
  params.set("page", String(page));
  const [t, data] = await Promise.all([
    getUI(),
    read<Neighborhood>("artifacts/node?" + params),
  ]);
  const node = data.node;
  if (!node || (!url && !data.total)) return null;
  return (
    <section className="panel article-body artifact-panel">
      <div className="eyebrow">
        <Icon kind={node.kind} />
        {t(kindLabel[node.kind])}
      </div>
      <h2>{node.label}</h2>
      <div className="evidence-links">
        <a href={node.url} rel="noreferrer" target="_blank">
          {t("Original source")} ↗
        </a>
        {node.document_id && (
          <Link href={"/documents/" + node.document_id}>
            {t("View record")} →
          </Link>
        )}
        <Link href="/graph?view=artifacts">
          {t("Browse research artifacts")} →
        </Link>
      </div>
      {data.edges.map((edge) => (
        <div key={edge.id} className="artifact-edge">
          <span className="subnote">
            {t(
              edge.outgoing
                ? edge.evidence.relation
                : (inverse[edge.evidence.relation] ?? edge.evidence.relation),
            )}
          </span>
          <Link className="artifact-peer" href={artifactPath(edge.peer.url)}>
            <Icon kind={edge.peer.kind} />
            {edge.peer.label} →
          </Link>
          <details>
            <summary>{t("Relationship evidence")}</summary>
            <EvidenceReceipt e={edge.evidence} />
          </details>
        </div>
      ))}
      {!data.total && <p>{t("No matching relationships in this scope.")}</p>}
      {pages(artifactPath(node.url), page, data.total, t)}
    </section>
  );
}
export async function ArtifactBrowser({
  q,
  kind,
  page,
}: {
  q: string;
  kind: string;
  page: number;
}) {
  const t = await getUI(),
    args = new URLSearchParams({ q, page: String(page) });
  if (kind) args.set("kind", kind);
  const data = await read<{
    items: (Artifact & { links: number })[];
    total: number;
  }>("artifacts?" + args);
  const url =
    "/graph?view=artifacts&q=" +
    encodeURIComponent(q) +
    "&kind=" +
    encodeURIComponent(kind);
  return (
    <section className="panel article-body artifact-panel">
      <h2>{t("Browse research artifacts")}</h2>
      <form className="filters" action="/graph">
        <input type="hidden" name="view" value="artifacts" />
        <input
          name="q"
          type="search"
          aria-label={t("Find by name or identifier")}
          placeholder={t("Find by name or identifier")}
          defaultValue={q}
          maxLength={200}
        />
        <select name="kind" aria-label={t("Artifact type")} defaultValue={kind}>
          <option value="">{t("All types")}</option>
          {Object.entries(kindLabel).map(([k, label]) => (
            <option key={k} value={k}>
              {t(label)}
            </option>
          ))}
        </select>
        <button className="range">{t("Search")}</button>
      </form>
      {data.items.map((n) => (
        <Link
          key={n.url}
          href={artifactPath(n.url)}
          className="artifact-result"
        >
          <Icon kind={n.kind} />
          <span>
            {n.label}
            <small>
              {t(kindLabel[n.kind])} · {n.url}
            </small>
          </span>
          <b>{n.links} →</b>
        </Link>
      ))}
      {!data.total && <p>{t("No matching relationships in this scope.")}</p>}
      {pages(url, page, data.total, t)}
    </section>
  );
}
