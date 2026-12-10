import { getUI } from "@/lib/ui";
import { requireOwner } from "@/lib/access";
import { Index, type Params } from "@/components/index";
export async function generateMetadata() {
  const t = await getUI();
  return { title: t("Knowledge collection") };
}
export default async function Page({
  searchParams,
}: {
  searchParams: Promise<Params>;
}) {
  await requireOwner();
  return <Index view="knowledge" searchParams={searchParams} />;
}
