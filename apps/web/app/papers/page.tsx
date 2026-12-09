import { Index, type Params } from "@/components/index";
export const metadata = { title: "Paper index" };
export default function Page({
  searchParams,
}: {
  searchParams: Promise<Params>;
}) {
  return <Index view="papers" searchParams={searchParams} />;
}
