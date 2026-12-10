"use server";
import { requireOwner } from "@/lib/access";
import { revalidatePath } from "next/cache";

export async function changeBookmark(
  id: number,
  _previous: string,
  form: FormData,
): Promise<string> {
  await requireOwner();
  const action = form.get("action");
  if (
    !Number.isSafeInteger(id) ||
    !["save", "edit", "remove"].includes(String(action))
  )
    return "Invalid record.";
  const tags = [
    ...new Set(
      String(form.get("tags") ?? "")
        .split(",")
        .map((t) => t.trim())
        .filter(Boolean),
    ),
  ];
  const note = String(form.get("note") ?? "");
  if (
    tags.length > 20 ||
    tags.some((t) => t.length > 64) ||
    note.length > 12000
  )
    return "Use up to 20 tags of 64 characters and a note under 12,001 characters.";
  const base = process.env.API_BASE_URL || "http://127.0.0.1:8000";
  try {
    const res = await fetch(base + "/api/v1/collections/default/items/" + id, {
      method: action === "remove" ? "DELETE" : "PUT",
      headers: { "Content-Type": "application/json" },
      body: action === "edit" ? JSON.stringify({ note, tags }) : undefined,
      signal: AbortSignal.timeout(8000),
    });
    if (!res.ok) return "Could not update this record. Try again.";
  } catch {
    return "The workspace API is unavailable.";
  }
  revalidatePath("/", "layout");
  return action === "remove"
    ? "Removed from collection."
    : "Saved to collection.";
}
