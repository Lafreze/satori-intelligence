import labels from "./translations.json";
export type Locale = "en" | "zh" | "ja";
export const languageNames = { en: "English", zh: "简体中文", ja: "日本語" };
export function localeValue(value: string | undefined): Locale | undefined {
  const lang = value?.toLowerCase().split("-")[0];
  if (lang === "en" || lang === "zh" || lang === "ja") return lang;
}
export function translator(locale: Locale) {
  const dictionary: Record<string, string[]> = labels;
  return (key: string) => {
    if (locale === "en") return key;
    const direct = dictionary[key]?.[locale === "zh" ? 0 : 1];
    if (direct) return direct;
    const captured = /^Captured (\d+) revision-specific excerpts\.$/.exec(key);
    if (captured)
      return locale === "zh"
        ? `已记录 ${captured[1]} 段对应版本的摘录。`
        : `対象の版から ${captured[1]} 件の抜粋を保存しました。`;
    const plan = /^Search the indexed metadata for up to (\d+) sources\.$/.exec(
      key,
    );
    if (plan)
      return locale === "zh"
        ? `在索引中检索最多 ${plan[1]} 个来源。`
        : `索引から最大 ${plan[1]} 件の出典を検索します。`;
    const coverage =
      /^Semantic coverage at retrieval was (\d+) of (\d+) eligible records\.$/.exec(
        key,
      );
    if (coverage)
      return locale === "zh"
        ? `检索时的语义索引覆盖为 ${coverage[1]}/${coverage[2]}。`
        : `検索時の意味検索の収録率は ${coverage[1]}/${coverage[2]} でした。`;
    return key;
  };
}
export function formatDate(value: string, locale: Locale, long = false) {
  return new Intl.DateTimeFormat(locale, {
    year: "numeric",
    month: long ? "long" : "short",
    day: "numeric",
    timeZone: "UTC",
  }).format(new Date(value));
}
