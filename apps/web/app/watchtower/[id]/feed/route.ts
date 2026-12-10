import type { NextRequest } from "next/server";
import { read } from "@/lib/api";
import type { WatchDetail } from "@/lib/watchtower";
const xml = (v: string) =>
  v
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
export async function GET(
  request: NextRequest,
  { params }: { params: Promise<{ id: string }> },
) {
  const { id } = await params;
  if (!/^[1-9]\d{0,9}$/.test(id)) return new Response(null, { status: 404 });
  const alerts = request.nextUrl.searchParams.get("alerts") === "1";
  const w = await read<WatchDetail>(
    "watchtower/" + id + "?public_only=true&alerts_only=" + alerts,
  );
  const publicSite = process.env.PUBLIC_SITE_URL;
  const origin = new URL(publicSite || request.nextUrl.origin);
  const host = request.headers.get("host") ?? "";
  if (!publicSite && process.env.RAILWAY_PUBLIC_DOMAIN) {
    origin.protocol = "https:";
    origin.host = process.env.RAILWAY_PUBLIC_DOMAIN;
    origin.port = "";
  } else if (
    !publicSite &&
    /^(localhost|127\.0\.0\.1|\[::1\])(:\d{1,5})?$/.test(host)
  ) {
    origin.host = host;
  }
  const base = new URL("/watchtower/" + id, origin);
  const items = w.reports
    .filter((r) => !alerts || r.alert)
    .map((r) => {
      const link = xml(base.href + "?before=" + (r.id + 1) + "#report-" + r.id);
      return (
        "<item><title>" +
        xml(w.name + " · " + r.created_at.slice(0, 10)) +
        "</title><link>" +
        link +
        "</link><guid>" +
        link +
        "</guid><pubDate>" +
        new Date(r.created_at).toUTCString() +
        "</pubDate><description>" +
        xml(
          [
            r.summary,
            ...(r.developments ?? []).map(
              (d) =>
                d.paper_title +
                " → " +
                d.target_title +
                " · " +
                d.evidence[d.evidence.length - 1].quote +
                " " +
                d.evidence[d.evidence.length - 1].source,
            ),
          ].join("\n"),
        ) +
        "</description></item>"
      );
    })
    .join("");
  return new Response(
    '<?xml version="1.0" encoding="UTF-8"?><rss version="2.0"><channel><title>' +
      xml(w.name) +
      "</title><link>" +
      xml(base.href) +
      "</link><description>" +
      xml(w.settings.keywords.join(" · ")) +
      "</description>" +
      items +
      "</channel></rss>",
    {
      headers: {
        "Content-Type": "application/rss+xml; charset=utf-8",
        "Cache-Control": "private, no-store",
      },
    },
  );
}
