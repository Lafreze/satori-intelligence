import type { Metadata } from "next";
import { getLocale, getUI } from "@/lib/ui";
import { isOwner } from "@/lib/access";
import { Shell } from "@/components/shell";
import "@fontsource-variable/dm-sans/wght.css";
import "@fontsource/instrument-serif/latin-400.css";
import "./globals.css";

export async function generateMetadata(): Promise<Metadata> {
  const t = await getUI();
  return {
    title: {
      default: t("Intelligence brief") + " · Satori",
      template: "%s · Satori Intelligence",
    },
    description:
      "A research workspace for AI papers, repositories and industry updates.",
  };
}
const themeScript = `try{const t=localStorage.getItem('satori-theme');document.documentElement.dataset.theme=t||(matchMedia('(prefers-color-scheme: dark)').matches?'dark':'light')}catch{}`;
export default async function Layout({
  children,
}: {
  children: React.ReactNode;
}) {
  const locale = await getLocale();
  return (
    <html lang={locale} suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: themeScript }} />
      </head>
      <body>
        <Shell locale={locale} owner={await isOwner()}>
          {children}
        </Shell>
      </body>
    </html>
  );
}
