import { Index, type Params } from "@/components/index";
export const metadata = { title: "Industry updates" };
export default function Page({
  searchParams,
}: {
  searchParams: Promise<Params>;
}) {
  return <Index view="industry" searchParams={searchParams} />;
}
