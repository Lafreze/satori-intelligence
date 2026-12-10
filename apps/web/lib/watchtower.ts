import type { Development } from "./artifacts";
import type { Source } from "./api";
import type { Locale } from "./locale";
export type WatchSettings = {
  keywords: string[];
  sources: Source[];
  semantic: boolean;
  threshold: number;
  cadence: "daily" | "weekly";
  weekday: number;
  clock: string;
  language: Locale;
  template: "brief" | "changelog";
  limit: number;
  alert_min: number;
};
export type Watch = {
  id: number;
  name: string;
  active: boolean;
  public: boolean;
  next_run: string;
  settings: WatchSettings;
};
type Revision = {
  title: string;
  version: number;
  updated_at: string;
  excerpt: string;
  metrics: Record<string, number>;
};
type Change = Revision & {
  external_id: string;
  previous: Revision | null;
  document_id: number;
  source: Source;
  url: string;
  run_id: number;
  checksum: string;
};
export type WatchReport = {
  id: number;
  created_at: string;
  summary: string;
  items: Change[];
  developments?: Development[];
  remaining: number;
  alert: boolean;
  template: "brief" | "changelog";
};
export type WatchDetail = Watch & {
  reports: WatchReport[];
  older: number | null;
};
export const weekdays = [
  "Monday",
  "Tuesday",
  "Wednesday",
  "Thursday",
  "Friday",
  "Saturday",
  "Sunday",
];
export function schedule(w: Watch, t: (key: string) => string) {
  return (
    (w.settings.cadence === "daily"
      ? t("Daily")
      : t(weekdays[w.settings.weekday])) +
    " · " +
    w.settings.clock +
    " JST"
  );
}
export function japanTime(value: string, locale: Locale) {
  return (
    new Intl.DateTimeFormat(locale, {
      dateStyle: "medium",
      timeStyle: "short",
      timeZone: "Asia/Tokyo",
    }).format(new Date(value)) + " JST"
  );
}
