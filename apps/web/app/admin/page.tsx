import { isOwner } from "@/lib/access";
import { getUI } from "@/lib/ui";
import { Button } from "@/components/ui/button";
export default async function Admin({
  searchParams,
}: {
  searchParams: Promise<{ error?: string }>;
}) {
  const t = await getUI();
  return (
    <section className="panel article-body admin-panel">
      <h1>{t("Workspace access")}</h1>
      {(await isOwner()) ? (
        <form action="/admin/logout" method="post">
          <Button>{t("Sign out")}</Button>
        </form>
      ) : (
        <form action="/admin/login" method="post" className="bookmark-form">
          <p>
            {t(
              "Visitors can browse the index and published Watchtower reports. Sign in to manage this workspace.",
            )}
          </p>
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
          <div>
            <Button>{t("Owner sign-in")}</Button>
          </div>
        </form>
      )}
    </section>
  );
}
