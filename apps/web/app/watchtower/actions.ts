"use server";
import { requireOwner } from "@/lib/access";
import { redirect } from "next/navigation";
import { revalidatePath } from "next/cache";
const base = () =>
  (process.env.API_BASE_URL || "http://127.0.0.1:8000") + "/api/v1/watchtower";
export async function saveWatch(
  id: number | null,
  _previous: string,
  form: FormData,
): Promise<string> {
  await requireOwner();
  if (id !== null && (!Number.isSafeInteger(id) || id < 1))
    return "Invalid topic.";
  const field = (k: string) => String(form.get(k) ?? "").trim();
  const settings = {
    keywords: [
      ...new Set(
        field("keywords")
          .split(/[,，、]/)
          .map((x) => x.trim())
          .filter(Boolean),
      ),
    ],
    sources: form.getAll("sources"),
    semantic: form.has("semantic"),
    threshold: Number(field("threshold")),
    cadence: field("cadence"),
    weekday: Number(field("weekday")),
    clock: field("clock"),
    language: field("language"),
    template: field("template"),
    limit: Number(field("limit")),
    alert_min: Number(field("alert_min")),
  };
  let result;
  try {
    const res = await fetch(base() + (id ? "/" + id : ""), {
      method: id ? "PUT" : "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        name: field("name"),
        public: form.has("public"),
        settings,
      }),
      signal: AbortSignal.timeout(10000),
    });
    if (!res.ok)
      return "Check the topic settings and select at least one source.";
    result = await res.json();
  } catch {
    return "The workspace API is unavailable.";
  }
  revalidatePath("/watchtower", "layout");
  redirect("/watchtower/" + result.id);
}
export async function changeWatch(id: number, action: string) {
  await requireOwner();
  if (
    !Number.isSafeInteger(id) ||
    id < 1 ||
    !["pause", "resume", "run"].includes(action)
  )
    throw Error("Invalid topic action");
  const res = await fetch(base() + "/" + id + "/" + action, { method: "POST" });
  if (!res.ok) throw Error("Topic could not be updated");
  revalidatePath("/watchtower", "layout");
}
