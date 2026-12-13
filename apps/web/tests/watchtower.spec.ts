import { expect, test } from "@playwright/test";

test("visitors choose a language and see only published topics", async ({
  page,
  baseURL,
}) => {
  test.skip(
    !process.env.E2E_OWNER_PASSWORD,
    "Requires owner authentication to be enabled",
  );
  await page.goto("/watchtower");
  await expect(page.locator('a[href^="/admin"]')).toHaveCount(0);
  expect(
    (
      await page.request.post("/admin", { headers: { Origin: baseURL! } })
    ).status(),
  ).toBe(403);
  await expect(
    page.getByRole("heading", { name: "Watchtower", exact: true }),
  ).toBeVisible();
  await expect(page.getByText("Create tracking topic")).toHaveCount(0);
  await page
    .getByRole("combobox", { name: "Interface language" })
    .selectOption("zh");
  await expect(page.getByRole("heading", { name: "研究瞭望台" })).toBeVisible();
  await page.getByRole("combobox", { name: "界面语言" }).selectOption("ja");
  await expect(
    page.getByRole("heading", { name: "ウォッチタワー" }),
  ).toBeVisible();
  await page.goto("/papers");
  await expect(
    page.getByRole("heading", { name: "論文索引", exact: true }),
  ).toBeVisible();
  await page.goto("/knowledge");
  await expect(page).toHaveURL(/\/admin$/);
  expect((await page.request.get("/research/1/events")).status()).toBe(403);
  expect(
    (
      await page.request.post("/watchtower", { headers: { Origin: baseURL! } })
    ).status(),
  ).toBe(403);
  await expect(
    page.getByRole("link", { name: /Satori Scarlet/ }),
  ).toHaveAttribute("href", "https://www.satoriscarlet.com/");
});
