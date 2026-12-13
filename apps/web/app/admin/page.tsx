import { LockKeyhole, LogOut } from "lucide-react";
import { isOwner } from "@/lib/access";
import { read } from "@/lib/api";
import { getUI } from "@/lib/ui";
import { Button } from "@/components/ui/button";
import { CollectionPanel, type Collection } from "./panel";

export async function generateMetadata() {
  const t = await getUI();
  return {
    title: t((await isOwner()) ? "Data collection" : "Workspace access"),
    robots: { index: false, follow: false },
  };
}

export default async function Admin({
  searchParams,
}: {
  searchParams: Promise<{ error?: string }>;
}) {
  const t = await getUI();
  if (!(await isOwner()))
    return (
      <section className="panel admin-panel">
        <span className="admin-symbol">
          <LockKeyhole size={21} />
        </span>
        <h1>{t("Workspace access")}</h1>
        <form action="/admin/login" method="post" className="bookmark-form">
          <label>
            {t("Owner password")}
            <input
              name="password"
              type="password"
              autoComplete="current-password"
              required
              maxLength={256}
            />
          </label>
          {(await searchParams).error && (
            <p role="alert">{t("Sign-in failed.")}</p>
          )}
          <Button>{t("Owner sign-in")}</Button>
        </form>
      </section>
    );
  const state = await read<Collection>("collection");
  return (
    <>
      <div className="eyebrow">
        <span className="line" />
        {t("Owner workspace")}
      </div>
      <div className="heading admin-heading">
        <h1>{t("Data collection")}</h1>
        <form action="/admin/logout" method="post">
          <Button variant="outline">
            <LogOut size={15} />
            {t("Sign out")}
          </Button>
        </form>
      </div>
      <CollectionPanel state={state} />
    </>
  );
}
