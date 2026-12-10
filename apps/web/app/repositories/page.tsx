import { getUI } from "@/lib/ui";
import { Index, type Params } from "@/components/index";
export async function generateMetadata() {
  const t = await getUI();
  return { title: t("Repositories") };
}
export default function Page({
  searchParams,
}: {
  searchParams: Promise<Params>;
}) {
  return <Index view="repositories" searchParams={searchParams} />;
}
