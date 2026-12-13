"use server";

import { revalidatePath } from "next/cache";
import { requireOwner } from "@/lib/access";

async function submit(path: "" | "/run", body: object) {
  await requireOwner();
  const base = process.env.API_BASE_URL || "http://127.0.0.1:8000";
  try {
    const response = await fetch(base + "/api/v1/collection" + path, {
      method: path ? "POST" : "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
      signal: AbortSignal.timeout(8000),
    });
    if (!response.ok) return "error";
    const result = await response.json();
    revalidatePath("/admin");
    if (path) return result.queued ? "queued" : "stale";
    return "saved";
  } catch {
    return "error";
  }
}

export async function saveSchedule(_: string, data: FormData) {
  return submit("", {
    cadence: data.get("cadence"),
    weekday: data.get("weekday"),
    clock: data.get("clock"),
  });
}

export async function requestCollection(_: string, data: FormData) {
  return submit("/run", { batch: data.get("batch") });
}
