import { formatDate } from "@/lib/locale";
import { getUI, getLocale } from "@/lib/ui";
import { requireOwner } from "@/lib/access";
import { randomUUID } from "node:crypto";
import Link from "next/link";
import { read, date } from "@/lib/api";
import type { Project } from "@/lib/research";
import { ResearchForm } from "@/components/research-form";
export async function generateMetadata() {
  const t = await getUI();
  return { title: t("Research workspace") };
}
export default async function Research({
  searchParams,
}: {
  searchParams: Promise<{ from?: string }>;
}) {
  const tr = await getUI();
  const locale = await getLocale();
  await requireOwner();
  const { from } = await searchParams;
  const [projects, config, previous] = await Promise.all([
    read<Project[]>("research"),
    read<{ synthesis_model: string | null }>("research/config"),
    from && /^\d{1,10}$/.test(from)
      ? read<Project>("research/" + from)
      : undefined,
  ]);
  return (
    <>
      <div className="eyebrow">
        <span className="line" />
        {tr("Research workspace")}{" "}
      </div>
      <div className="heading">
        <h1>{tr("Research projects")}</h1>
      </div>
      <p>
        <Link className="text-link" href="/research/compare">
          {tr("Paper experiment comparison")} →
        </Link>
      </p>
      <ResearchForm
        requestKey={randomUUID()}
        model={config.synthesis_model}
        previous={previous}
      />
      <section className="panel article-body">
        <h2>{tr("Project history")}</h2>
        {projects.length === 0 && (
          <p className="subnote">
            {tr("Submitted questions and reports appear here.")}{" "}
          </p>
        )}
        {projects.map((p) => (
          <div key={p.id} className="project-row">
            <Link className="text-link" href={"/research/" + p.id}>
              {p.question}
            </Link>
            <div className="meta">
              <span className="tag">{tr(p.status)}</span>
              <span>{formatDate(p.created_at, locale)}</span>
            </div>
          </div>
        ))}
      </section>
    </>
  );
}
