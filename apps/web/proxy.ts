import { NextRequest, NextResponse } from "next/server";
import { sessionName, validSession } from "@/lib/session";

export function proxy(request: NextRequest) {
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
  res.headers.set("X-Content-Type-Options", "nosniff");
  res.headers.set("Referrer-Policy", "strict-origin-when-cross-origin");
  res.headers.set(
    "Content-Security-Policy",
    "frame-ancestors 'none'; object-src 'none'; base-uri 'self'",
  );
  return res;
}
