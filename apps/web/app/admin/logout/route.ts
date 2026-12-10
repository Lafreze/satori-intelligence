import { NextResponse } from "next/server";
import { sessionName } from "@/lib/session";
export function POST() {
  const res = new NextResponse(null, {
    status: 303,
    headers: { Location: "/", "Cache-Control": "no-store" },
  });
  res.cookies.delete(sessionName);
  return res;
}
