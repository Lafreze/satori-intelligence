"use client";
import { createContext, useContext } from "react";
import { languageNames, translator, type Locale } from "@/lib/locale";
export const LanguageContext = createContext<Locale>("en");
export function useUI() {
  return translator(useContext(LanguageContext));
}
export function LanguageSwitch() {
  const locale = useContext(LanguageContext);
  return (
    <select
      className="language-switch"
      aria-label={translator(locale)("Interface language")}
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
  );
}
