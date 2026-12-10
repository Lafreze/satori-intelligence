"use client";
import { useUI } from "@/components/language";
import { useState } from "react";
import { useRouter } from "next/navigation";
export function Preferences({
  days,
  mode,
  topics,
  choices,
}: {
  days: string;
  mode: string;
  topics: string[];
  choices: { slug: string; label: string }[];
}) {
  const t = useUI(),
    router = useRouter(),
    [chosen, setChosen] = useState(topics);
  function save(name: string, value: string) {
    document.cookie =
      name + "=" + value + "; Path=/; SameSite=Lax; Max-Age=31536000";
    router.refresh();
  }
  return (
    <div className="panel article-body preference-form">
      <label>
        {t("Default trend window")}
        <select
          defaultValue={days}
          onChange={(e) => save("satori_days", e.target.value)}
        >
          {["7", "30", "90"].map((n) => (
            <option key={n} value={n}>
              {n} {t("days")}
            </option>
          ))}
        </select>
      </label>
      <label>
        {t("Retrieval method")}
        <select
          defaultValue={mode}
          onChange={(e) => save("satori_mode", e.target.value)}
        >
          {[
            ["hybrid", "Hybrid ranking"],
            ["lexical", "Full text"],
            ["semantic", "Semantic"],
            ["literal", "Literal keyword"],
          ].map(([v, k]) => (
            <option key={v} value={v}>
              {t(k)}
            </option>
          ))}
        </select>
      </label>
      <fieldset>
        <legend>{t("Follow technologies on the overview")}</legend>
        {choices.map((x) => (
          <label key={x.slug}>
            {t(x.label)}
            <input
              type="checkbox"
              checked={chosen.includes(x.slug)}
              onChange={(e) => {
                const next = e.target.checked
                  ? [...chosen, x.slug]
                  : chosen.filter((s) => s !== x.slug);
                setChosen(next);
                save("satori_interests", next.join(","));
              }}
            />
          </label>
        ))}
      </fieldset>
    </div>
  );
}
