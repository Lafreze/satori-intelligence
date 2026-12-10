import { read } from "@/lib/api";
import type { TrendReport } from "@/lib/insights";
import { getUI } from "@/lib/ui";
import { preferences } from "@/lib/preferences";
import { Preferences } from "./preferences";
export async function generateMetadata() {
  const t = await getUI();
  return { title: t("Preferences") };
}
export default async function Settings() {
  const [t, p, data] = await Promise.all([
    getUI(),
    preferences(),
    read<TrendReport>("insights/trends?days=30"),
  ]);
  return (
    <>
      <div className="eyebrow">{t("Workspace")}</div>
      <div className="heading">
        <h1>{t("Preferences")}</h1>
      </div>
      <p className="subnote">{t("Defaults are saved in this browser.")}</p>
      <Preferences
        {...p}
        choices={data.topics.map(({ slug, label }) => ({ slug, label }))}
      />
    </>
  );
}
