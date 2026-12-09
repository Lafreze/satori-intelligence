import { RecordDetail } from "@/components/record-detail";
export const metadata = { title: "Paper record" };
export default function Page({ params }: { params: Promise<{ id: string }> }) {
  return <RecordDetail params={params} paperOnly={true} />;
}
