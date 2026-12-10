import { isOwner } from "@/lib/access";
export async function GET(
  req: Request,
  { params }: { params: Promise<{ id: string }> },
) {
  if (!(await isOwner())) return new Response(null, { status: 403 });
  const { id } = await params;
  if (!/^\d{1,10}$/.test(id)) return new Response(null, { status: 404 });
  const cursor =
    req.headers.get("Last-Event-ID") ||
    new URL(req.url).searchParams.get("after") ||
    "0";
  if (!/^\d{1,12}$/.test(cursor)) return new Response(null, { status: 400 });
  const base = process.env.API_BASE_URL || "http://127.0.0.1:8000";
  const res = await fetch(
    base + "/api/v1/research/" + id + "/events?after=" + cursor,
    { cache: "no-store", signal: req.signal },
  );
  return new Response(res.body, {
    status: res.status,
    headers: {
      "Content-Type": "text/event-stream",
      "Cache-Control": "no-cache",
      "X-Accel-Buffering": "no",
    },
  });
}
