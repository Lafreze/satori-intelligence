import { cookies } from "next/headers";
export async function preferences() {
  const c = await cookies(),
    days = c.get("satori_days")?.value,
    mode = c.get("satori_mode")?.value;
  const topics = (c.get("satori_interests")?.value ?? "")
    .split(",")
    .filter((v) => /^[a-z-]{1,40}$/.test(v))
    .slice(0, 9);
  return {
    topics,
    days: days === "7" || days === "90" ? days : "30",
    mode:
      mode && ["lexical", "semantic", "literal"].includes(mode)
        ? mode
        : "hybrid",
  };
}
