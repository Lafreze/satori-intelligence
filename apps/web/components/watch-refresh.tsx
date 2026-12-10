"use client";
import { useRouter } from "next/navigation";
import { useEffect } from "react";

export function WatchRefresh({
  due,
  pending,
}: {
  due: string;
  pending: boolean;
}) {
  const router = useRouter();
  useEffect(() => {
    let timer: ReturnType<typeof setTimeout>;
    function poll() {
      const delay = Date.parse(due) - Date.now();
      if (pending || delay <= 0) router.refresh();
      timer = setTimeout(
        poll,
        pending || delay <= 0 ? 5000 : Math.min(delay + 1000, 86400000),
      );
    }
    timer = setTimeout(
      poll,
      Math.max(
        1000,
        Math.min(
          pending ? 5000 : 86400000,
          Date.parse(due) - Date.now() + 1000,
        ),
      ),
    );
    return () => clearTimeout(timer);
  }, [due, pending, router]);
  return null;
}
