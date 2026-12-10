import { NextRequest, NextResponse } from "next/server";
import { equal, issueSession, lifetime, sessionName } from "@/lib/session";

// One owner and one web process. A rolling cap bounds guesses without trusting client IP headers.
const failures: number[] = [];
export async function POST(req: NextRequest) {
  const length = Number(req.headers.get("content-length") ?? -1);
  if (length < 0 || !Number.isSafeInteger(length) || length > 2048)
    return new NextResponse(null, { status: 413 });
  if (
    req.headers.get("content-type")?.split(";")[0] !==
    "application/x-www-form-urlencoded"
  )
    return new NextResponse(null, { status: 415 });
  const secret = process.env.WORKSPACE_PASSWORD;
  const form = new URLSearchParams(await req.text());
  const now = Date.now();
  while (failures.length && failures[0] <= now - 60000) failures.shift();
  if (failures.length >= 12)
    return new NextResponse(null, {
      status: 429,
      headers: { "Retry-After": "60" },
    });
  if (!secret || !equal(String(form.get("password") || ""), secret)) {
    failures.push(now);
    return new NextResponse(null, {
      status: 303,
      headers: { Location: "/admin?error=1", "Cache-Control": "no-store" },
    });
  }
  const res = new NextResponse(null, {
    status: 303,
    headers: { Location: "/watchtower", "Cache-Control": "no-store" },
  });
  res.cookies.set(sessionName, issueSession(secret), {
    httpOnly: true,
    secure:
      !!process.env.RAILWAY_ENVIRONMENT_ID || req.nextUrl.protocol === "https:",
    sameSite: "strict",
    path: "/",
    maxAge: lifetime,
  });
  return res;
}
