import { Index, type Params } from "@/components/index";
export const metadata = { title: "Search intelligence" };
export default function Page({
  searchParams,
}: {
  searchParams: Promise<Params>;
}) {
  return <Index view="search" searchParams={searchParams} />;
}
