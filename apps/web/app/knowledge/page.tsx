import { Index, type Params } from "@/components/index";
export const metadata = { title: "Knowledge collection" };
export default function Page({
  searchParams,
}: {
  searchParams: Promise<Params>;
}) {
  return <Index view="knowledge" searchParams={searchParams} />;
}
