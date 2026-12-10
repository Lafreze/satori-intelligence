import { cache } from "react";
import { cookies, headers } from "next/headers";
import { localeValue, translator } from "./locale";

export const getLocale = cache(async () => {
  const chosen = localeValue((await cookies()).get("satori_lang")?.value);
  if (chosen) return chosen;
  const preferences = ((await headers()).get("accept-language") ?? "")
    .split(",")
    .map((v) => {
      const [tag, quality] = v.trim().split(";q=");
      return {
        locale: localeValue(tag),
        priority: quality === undefined ? 1 : Number(quality),
      };
    })
    .filter((v) => v.locale && v.priority > 0)
    .sort((a, b) => b.priority - a.priority);
  return preferences[0]?.locale ?? "en";
});
export async function getUI() {
  return translator(await getLocale());
}
