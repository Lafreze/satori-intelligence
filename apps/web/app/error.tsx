"use client";
import { Button } from "@/components/ui/button";
export default function ErrorView({ reset }: { reset: () => void }) {
  return (
    <section className="empty">
      <h1>Index unavailable</h1>
      <p>Check the API connection and try again.</p>
      <Button onClick={reset}>Try again</Button>
    </section>
  );
}
