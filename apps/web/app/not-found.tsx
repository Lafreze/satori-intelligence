import Link from "next/link";
export default function NotFound() {
  return (
    <section className="empty">
      <h1>Page not found</h1>
      <Link className="text-link" href="/papers">
        Browse the paper index →
      </Link>
    </section>
  );
}
