"use client";
import { useRouter } from "next/navigation";
import { useEffect } from "react";

export function WatchRefresh({
  due,
  pending,
}: {
  due: string | null;
  pending: boolean;
}) {
  const router = useRouter();
  useEffect(() => {
    if (!due && !pending) return;
    const target = due ? Date.parse(due) : Infinity;
    let timer: ReturnType<typeof setTimeout>;
    function poll() {
      const delay = target - Date.now();
      if (!document.hidden && (pending || delay <= 0)) router.refresh();
      timer = setTimeout(
        poll,
        pending || delay <= 0 ? 5000 : Math.min(delay + 1000, 86400000),
      );
    }
    timer = setTimeout(
      poll,
      Math.max(
        1000,
        Math.min(pending ? 5000 : 86400000, target - Date.now() + 1000),
      ),
    );
    return () => clearTimeout(timer);
  }, [due, pending, router]);
  return null;
}
