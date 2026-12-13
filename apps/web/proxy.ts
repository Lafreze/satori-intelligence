import { NextRequest, NextResponse } from "next/server";
import { sessionName, validSession } from "@/lib/session";

export function proxy(request: NextRequest) {
  const { pathname, search } = request.nextUrl;
  const comparison = pathname === "/research/compare";
  const expensiveRoute =
    comparison || (search && ["/graph", "/search"].includes(pathname));
  if (
    expensiveRoute &&
    /\b(ClaudeBot|GPTBot|CCBot|Bytespider)\b/i.test(
      request.headers.get("user-agent") ?? "",
    )
  ) {
    return new NextResponse(null, {
      status: 403,
      headers: { "Cache-Control": "private, no-store" },
    });
  }
  if (comparison && request.method === "HEAD") {
    return new NextResponse(null, { headers: { "Cache-Control": "no-store" } });
  }
  if (!["GET", "HEAD"].includes(request.method)) {
    const origin = request.headers.get("origin");
    let originHost;
    try {
      originHost = new URL(origin ?? "").host;
    } catch {
      return new NextResponse(null, { status: 403 });
    }
    if (originHost !== request.headers.get("host"))
      return new NextResponse(null, { status: 403 });
    if (
      request.nextUrl.pathname !== "/admin/login" &&
      !validSession(request.cookies.get(sessionName)?.value)
    )
      return new NextResponse(null, { status: 403 });
  }
  const res = NextResponse.next();
  if (
    (comparison && search) ||
    pathname === "/admin" ||
    pathname.startsWith("/admin/")
  )
    res.headers.set("X-Robots-Tag", "noindex, nofollow");
  res.headers.set("X-Content-Type-Options", "nosniff");
  res.headers.set("Referrer-Policy", "strict-origin-when-cross-origin");
  res.headers.set(
    "Content-Security-Policy",
    "frame-ancestors 'none'; object-src 'none'; base-uri 'self'",
  );
  return res;
}
