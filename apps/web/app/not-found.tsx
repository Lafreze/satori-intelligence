import { getUI } from "@/lib/ui";
import Link from "next/link";
export default async function NotFound() {
  const tr = await getUI();
  return (
    <section className="empty">
      <h1>{tr("Page not found")}</h1>
      <Link className="text-link" href="/papers">
        {tr("Browse the paper index →")}{" "}
      </Link>
    </section>
  );
}
