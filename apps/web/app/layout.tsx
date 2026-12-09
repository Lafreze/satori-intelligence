import type { Metadata } from "next";
import { Shell } from "@/components/shell";
import "@fontsource-variable/dm-sans/wght.css";
import "@fontsource/instrument-serif/latin-400.css";
import "./globals.css";

export const metadata: Metadata = {
  title: {
    default: "Intelligence brief · Satori",
    template: "%s · Satori Intelligence",
  },
  description: "A research workspace for AI papers, repositories and industry updates.",
};
const themeScript = `try{const t=localStorage.getItem('satori-theme');document.documentElement.dataset.theme=t||(matchMedia('(prefers-color-scheme: dark)').matches?'dark':'light')}catch{}`;
export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: themeScript }} />
      </head>
      <body>
        <Shell>{children}</Shell>
      </body>
    </html>
  );
}
