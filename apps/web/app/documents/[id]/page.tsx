import { RecordDetail } from "@/components/record-detail";
export const metadata = { title: "Research record" };
export default function Page({ params }: { params: Promise<{ id: string }> }) {
  return <RecordDetail params={params} paperOnly={false} />;
}
