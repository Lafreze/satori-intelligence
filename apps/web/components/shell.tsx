"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  Activity,
  Columns2,
  SlidersHorizontal,
  Box,
  FlaskConical,
  Settings,
  Search,
  Telescope,
  Trophy,
  GitFork,
  Rss,
  Bookmark,
  BookOpen,
  ChevronRight,
  Compass,
  Network,
  Radar,
  Layers3,
  Menu,
  Moon,
  PanelLeft,
  Sun,
  X,
} from "lucide-react";
import { Fragment, useState, useEffect } from "react";
import { Button } from "@/components/ui/button";

import { LanguageContext, LanguageSwitch, useUI } from "./language";
import { translator, type Locale } from "@/lib/locale";
const links = [
  { path: "/", label: "Overview", icon: Compass },
  { path: "/search", label: "Search", icon: Search },
  {
    path: "/admin",
    label: "Data collection",
    icon: SlidersHorizontal,
    private: true,
    section: "Owner workspace",
  },
  { path: "/activity", label: "Ingestion runs", icon: Activity, private: true },
  { path: "/research", label: "Research", icon: Telescope, private: true },
  { path: "/knowledge", label: "Knowledge", icon: Bookmark, private: true },
  {
    path: "/papers",
    label: "Paper index",
    icon: BookOpen,
    section: "Research sources",
  },
  { path: "/repositories", label: "Repositories", icon: GitFork },
  { path: "/models", label: "Model catalog", icon: Box },
  { path: "/industry", label: "Industry", icon: Rss },
  {
    path: "/research/compare",
    label: "Compare papers",
    icon: Columns2,
    section: "Analysis tools",
  },
  { path: "/sota", label: "Benchmark leaders", icon: Trophy },
  { path: "/graph", label: "Knowledge graph", icon: Network },
  { path: "/analytics", label: "Analytics", icon: Layers3 },
  { path: "/watchtower", label: "Watchtower", icon: Radar },
  { path: "/lab", label: "Evaluation lab", icon: FlaskConical },
  { path: "/settings", label: "Preferences", icon: Settings },
];
function ThemeControl() {
  const tr = useUI();
  const [dark, setDark] = useState(false);
  useEffect(() => {
    setDark(document.documentElement.dataset.theme === "dark");
  }, []);
  function toggle() {
    document.documentElement.dataset.theme = dark ? "light" : "dark";
    try {
      localStorage.setItem("satori-theme", dark ? "light" : "dark");
    } catch {}
    setDark(!dark);
  }
  return (
    <Button
      className="theme-control"
      variant="ghost"
      size="icon"
      onClick={toggle}
      aria-label={dark ? tr("Use light theme") : tr("Use dark theme")}
    >
      {dark ? <Sun size={16} /> : <Moon size={16} />}
    </Button>
  );
}
export function Shell({
  children,
  locale,
  owner,
}: {
  children: React.ReactNode;
  locale: Locale;
  owner: boolean;
}) {
  const tr = translator(locale);

  const pathname = usePathname();
  const [open, setOpen] = useState(false);
  const selected =
    links.find((link) => pathname === link.path && (owner || !link.private)) ??
    links.find(
      (link) =>
        (owner || !link.private) && pathname.startsWith(link.path + "/"),
    );
  return (
    <LanguageContext.Provider value={locale}>
      <div className="workspace">
        <a className="skip" href="#content">
          {tr("Skip to content")}{" "}
        </a>
        {open && (
          <button
            className="scrim"
            aria-label={tr("Close navigation")}
            onClick={() => setOpen(false)}
          />
        )}
        <aside className={"rail " + (open ? "open" : "")}>
          <Link href="/" className="brand" onClick={() => setOpen(false)}>
            <span className="brandmark">
              <Layers3 size={26} />
            </span>
            <span>
              Satori<small>INTELLIGENCE</small>
            </span>
          </Link>
          <nav>
            {links
              .filter((link) => owner || !link.private)
              .map(({ path, label, section, icon: Icon }) => (
                <Fragment key={path}>
                  {section && <div className="rail-section">{tr(section)}</div>}
                  <Link
                    prefetch={false}
                    href={path}
                    onClick={() => setOpen(false)}
                    aria-current={selected?.path === path ? "page" : undefined}
                  >
                    <Icon size={17} />
                    {tr(label)}
                  </Link>
                </Fragment>
              ))}
          </nav>
        </aside>
        <div className="stage">
          <header className="topbar">
            <Button
              variant="ghost"
              size="icon"
              className="mobile-nav"
              aria-label={tr("Toggle navigation")}
              aria-expanded={open}
              onClick={() => setOpen(!open)}
            >
              {open ? <X /> : <Menu />}
            </Button>
            <PanelLeft size={16} className="desk-icon" />
            <span className="crumb">{tr("Workspace")}</span>
            <ChevronRight size={13} />
            <strong>{tr(selected?.label ?? "Workspace access")}</strong>
            <div className="top-actions">
              <LanguageSwitch />
              <ThemeControl />
            </div>
          </header>
          <main id="content">{children}</main>
          <footer className="site-credit">
            <a href="https://www.satoriscarlet.com/" rel="author">
              © {new Date().getUTCFullYear()} Satori Scarlet
            </a>
          </footer>
        </div>
      </div>
    </LanguageContext.Provider>
  );
}
