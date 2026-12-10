"use server";
import { requireOwner } from "@/lib/access";
import { redirect } from "next/navigation";
import { revalidatePath } from "next/cache";
const base = () =>
  (process.env.API_BASE_URL || "http://127.0.0.1:8000") + "/api/v1/research";
export async function submitResearch(
  _previous: string,
  form: FormData,
): Promise<string> {
  await requireOwner();
  const value = (k: string) => String(form.get(k) ?? "").trim();
  const left = value("paper_a"),
    right = value("paper_b");
  if (Boolean(left) !== Boolean(right))
    return "Enter both versioned paper IDs.";
  if (value("since") && value("until") && value("since") > value("until"))
    return "Choose an end date after the start date.";
  let id: number;
  try {
    const response = await fetch(base(), {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        question: value("question"),
        ...(left && right
          ? { comparison: { left, right }, include_context: true }
          : {}),
        request_key: value("request_key"),
        max_output_tokens: Number(value("budget") || "700"),
        source: value("source") || null,
        since: value("since") || null,
        until: value("until") || null,
        max_sources: Number(value("max_sources")),
        synthesis: value("method") === "model",
        language: value("language") || "English",
      }),
    });
    if (!response.ok)
      return "Could not submit the request. Check the question, dates and model settings.";
    id = (await response.json()).id;
  } catch {
    return "The research API is unavailable.";
  }
  revalidatePath("/research");
  redirect("/research/" + id);
}
export async function cancelResearch(id: number) {
  await requireOwner();
  if (!Number.isSafeInteger(id)) return;
  const response = await fetch(base() + "/" + id + "/cancel", {
    method: "POST",
  });
  if (!response.ok) throw new Error("Could not cancel the research project");
  revalidatePath("/research/" + id);
}

export async function reviewFinding(id: number, index: number, data: FormData) {
  await requireOwner();
  const res = await fetch(base() + "/" + id + "/reviews/" + index, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      verdict: data.get("verdict"),
      note: data.get("note") ?? "",
    }),
  });
  if (!res.ok) throw new Error("Review could not be saved");
  revalidatePath("/research/" + id);
}

export async function saveComparison(
  _: string,
  form: FormData,
): Promise<string> {
  await requireOwner();
  const get = (key: string) => String(form.get(key) ?? "").trim();
  const fields = (keys: string[]) =>
    Object.fromEntries(keys.map((k) => [k, get(k)]));
  const expected = fields([
    "value",
    "metric",
    "baseline",
    "baseline_value",
    "condition",
    "expected",
  ]);
  const assertion = Object.values(expected).some(Boolean)
    ? { ...expected, ...fields(["side", "dataset"]) }
    : null;
  if (Boolean(expected.condition) !== Boolean(expected.expected))
    return "Choose a condition and enter its expected value.";
  let id: number;
  try {
    const response = await fetch(base(), {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        question: get("question"),
        request_key: get("request_key"),
        comparison: {
          ...fields(["left", "right", "lt", "rt", "lm", "rm", "lb", "rb"]),
          full: get("full") === "1",
          assertion,
        },
      }),
    });
    if (!response.ok) return "Could not save the selected comparison.";
    id = (await response.json()).id;
  } catch {
    return "The research API is unavailable.";
  }
  revalidatePath("/research");
  redirect("/research/" + id);
}
