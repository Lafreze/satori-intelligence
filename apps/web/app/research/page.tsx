import { randomUUID } from "node:crypto";
import Link from "next/link";
import { read, date } from "@/lib/api";
import type { Project } from "@/lib/research";
import { ResearchForm } from "@/components/research-form";
export const metadata = { title: "Research workspace" };
export default async function Research({
  searchParams,
}: {
  searchParams: Promise<{ from?: string }>;
}) {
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
        Research workspace
      </div>
      <div className="heading">
        <h1>Research projects</h1>
      </div>
      <ResearchForm
        requestKey={randomUUID()}
        model={config.synthesis_model}
        previous={previous}
      />
      <section className="panel article-body">
        <h2>Project history</h2>
        {projects.length === 0 && (
          <p className="subnote">
            Submitted questions and reports appear here.
          </p>
        )}
        {projects.map((p) => (
          <div key={p.id} className="project-row">
            <Link className="text-link" href={"/research/" + p.id}>
              {p.question}
            </Link>
            <div className="meta">
              <span className="tag">{p.status}</span>
              <span>{date(p.created_at)}</span>
            </div>
          </div>
        ))}
      </section>
    </>
  );
}
