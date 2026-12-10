"use client";
import { useUI } from "@/components/language";
import { Button } from "@/components/ui/button";
export default function ErrorView({ reset }: { reset: () => void }) {
  const tr = useUI();
  return (
    <section className="empty">
      <h1>{tr("Index unavailable")}</h1>
      <p>{tr("Check the API connection and try again.")}</p>
      <Button onClick={reset}>{tr("Try again")}</Button>
    </section>
  );
}
