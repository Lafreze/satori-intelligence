import { getUI } from "@/lib/ui";
import { RecordDetail } from "@/components/record-detail";
export async function generateMetadata() {
  const t = await getUI();
  return { title: t("Paper record") };
}
export default function Page({ params }: { params: Promise<{ id: string }> }) {
  return <RecordDetail params={params} paperOnly={true} />;
}
