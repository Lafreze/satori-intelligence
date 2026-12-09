import { Index, type Params } from "@/components/index";
export const metadata = { title: "Repositories" };
export default function Page({
  searchParams,
}: {
  searchParams: Promise<Params>;
}) {
  return <Index view="repositories" searchParams={searchParams} />;
}
