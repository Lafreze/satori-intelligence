"use client";
import { useUI } from "@/components/language";
import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { terminal, type ResearchEvent } from "@/lib/research";
export function Progress({
  id,
  initial,
  status,
}: {
  id: number;
  initial: ResearchEvent[];
  status: string;
}) {
  const tr = useUI();
  const router = useRouter();
  const [events, setEvents] = useState(initial);
  const [reconnecting, setReconnecting] = useState(false);
  useEffect(() => {
    setEvents(initial);
    if (terminal(status)) return;
    if (initial.some((e) => terminal(e.status))) {
      router.refresh();
      return;
    }
    const stream = new EventSource(
      "/research/" + id + "/events?after=" + (initial.at(-1)?.id ?? 0),
    );
    stream.onopen = () => setReconnecting(false);
    stream.onerror = () => setReconnecting(true);
    stream.onmessage = (e) => {
      const item = JSON.parse(e.data) as ResearchEvent;
      setEvents((old) =>
        old.some((r) => r.id === item.id) ? old : [...old, item],
      );
      if (terminal(item.status)) {
        stream.close();
        router.refresh();
      }
    };
    return () => stream.close();
  }, [id, initial, status, router]);
  return (
    <section className="panel article-body">
      <h2>{tr("Execution timeline")}</h2>
      {reconnecting && !terminal(status) && (
        <p role="status">{tr("Reconnecting to progress updates…")}</p>
      )}
      <ol className="timeline">
        {events.map((e) => (
          <li key={e.id}>
            <strong>{tr(e.status)}</strong> {tr(e.message)}
          </li>
        ))}
      </ol>
    </section>
  );
}
