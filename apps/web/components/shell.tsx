"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  Activity,
  Search,
  Telescope,
  GitFork,
  Rss,
  Bookmark,
  BookOpen,
  ChevronRight,
  Compass,
  Database,
  Layers3,
  Menu,
  Moon,
  PanelLeft,
  Sun,
  X,
} from "lucide-react";
import { useState, useEffect } from "react";
import { Button } from "@/components/ui/button";

const links = [
  { path: "/", label: "Overview", icon: Compass },
  { path: "/papers", label: "Paper index", icon: BookOpen },
  { path: "/repositories", label: "Repositories", icon: GitFork },
  { path: "/industry", label: "Industry", icon: Rss },
  { path: "/search", label: "Search", icon: Search },
  { path: "/research", label: "Research", icon: Telescope },
  { path: "/knowledge", label: "Knowledge", icon: Bookmark },
  { path: "/analytics", label: "Analytics", icon: Layers3 },
  { path: "/activity", label: "Ingestion runs", icon: Activity },
];
function ThemeControl() {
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
      variant="outline"
      size="icon"
      onClick={toggle}
      aria-label={dark ? "Use light theme" : "Use dark theme"}
    >
      {dark ? <Sun size={16} /> : <Moon size={16} />}
    </Button>
  );
}
export function Shell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const [open, setOpen] = useState(false);
  const selected = links.find((link) =>
    link.path === "/" ? pathname === "/" : pathname.startsWith(link.path),
  );
  return (
    <div className="workspace">
      <a className="skip" href="#content">
        Skip to content
      </a>
      {open && (
        <button
          className="scrim"
          aria-label="Close navigation"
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
        <div className="rail-section">Workspace</div>
        <nav>
          {links.map(({ path, label, icon: Icon }) => (
            <Link
              key={path}
              href={path}
              onClick={() => setOpen(false)}
              aria-current={selected?.path === path ? "page" : undefined}
            >
              <Icon size={17} />
              {label}
            </Link>
          ))}
        </nav>
        <div className="rail-bottom">
          <Database size={18} />
          <div>
            Local workspace<small>Personal research index</small>
          </div>
        </div>
      </aside>
      <div className="stage">
        <header className="topbar">
          <Button
            variant="ghost"
            size="icon"
            className="mobile-nav"
            aria-label="Toggle navigation"
            aria-expanded={open}
            onClick={() => setOpen(!open)}
          >
            {open ? <X /> : <Menu />}
          </Button>
          <PanelLeft size={16} className="desk-icon" />
          <span className="crumb">Workspace</span>
          <ChevronRight size={13} />
          <strong>{selected?.label ?? "Workspace"}</strong>
          <div className="top-actions">
            <ThemeControl />
          </div>
        </header>
        <main id="content">{children}</main>
      </div>
    </div>
  );
}
