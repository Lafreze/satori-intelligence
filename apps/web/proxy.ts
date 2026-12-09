import { createHash, timingSafeEqual } from "node:crypto";
import { NextRequest, NextResponse } from "next/server";

function digest(value: string) {
  return createHash("sha256").update(value).digest();
}

export function proxy(request: NextRequest) {
  const password = process.env.WORKSPACE_PASSWORD;
  if (!password) {
    if (process.env.RAILWAY_ENVIRONMENT_ID) {
      return new NextResponse("Workspace access is awaiting configuration.", { status: 503 });
    }
    return NextResponse.next();
  }

  const expected = "Basic " + Buffer.from("satori:" + password).toString("base64");
  if (timingSafeEqual(digest(request.headers.get("authorization") ?? ""), digest(expected))) {
    return NextResponse.next();
  }
  return new NextResponse("Sign in to Satori Intelligence.", {
    status: 401,
    headers: {
      "WWW-Authenticate": 'Basic realm="Satori Intelligence", charset="UTF-8"',
      "Cache-Control": "no-store",
    },
  });
}
