"use client";
import { Languages, ChevronDown } from "lucide-react";
import { createContext, useContext, useEffect, useState } from "react";
import { languageNames, translator, type Locale } from "@/lib/locale";
export const LanguageContext = createContext<Locale>("en");
export function useUI() {
  return translator(useContext(LanguageContext));
}
export function LanguageSwitch() {
  const locale = useContext(LanguageContext);
  const [ready, setReady] = useState(false);
  useEffect(() => setReady(true), []);
  return (
    <label className="language-control">
      <Languages size={16} aria-hidden="true" />
      <span aria-hidden="true">{languageNames[locale]}</span>
      <ChevronDown size={12} aria-hidden="true" />
      <select
        className="language-switch"
        aria-label={translator(locale)("Interface language")}
        disabled={!ready}
        value={locale}
        onChange={(e) => {
          document.cookie =
            "satori_lang=" +
            e.target.value +
            "; Path=/; Max-Age=31536000; SameSite=Lax";
          window.location.reload();
        }}
      >
        {Object.entries(languageNames).map(([k, v]) => (
          <option key={k} value={k} lang={k}>
            {v}
          </option>
        ))}
      </select>
    </label>
  );
}
