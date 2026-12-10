import { isOwner } from "@/lib/access";
import { read } from "@/lib/api";
export async function GET() {
  if (!(await isOwner()))
    return new Response(null, {
      status: 403,
      headers: { "Cache-Control": "no-store" },
    });
  const entries = await read<unknown[]>("collection/export");
  return Response.json(
    { format: "satori-collection-v1", entries },
    {
      headers: {
        "Content-Disposition": 'attachment; filename="satori-collection.json"',
        "Cache-Control": "private, no-store",
      },
    },
  );
}
