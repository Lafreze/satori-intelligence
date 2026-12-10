import { test, expect } from "@playwright/test";

test("explore observed trends and the source behind a graph edge", async ({
  page,
}) => {
  await page.goto("/");
  await page.getByRole("link", { name: "Explore trends" }).click();
  await expect(
    page.getByRole("heading", { name: "Industry and technology trends" }),
  ).toBeVisible();
  await page
    .locator(".signal-sources")
    .getByRole("link", { name: "Hugging Face Blog" })
    .click();
  await expect(page).toHaveURL(/source=rss/);
  await page.getByRole("link", { name: "Current evidence" }).click();
  await expect(page).toHaveURL(/\/graph\?/);
  await page.goto("/graph?topic=agent-memory");
  await page.locator(".neighbor").first().click();
  await expect(page.locator(".edge-proof blockquote")).not.toBeEmpty();
  await page.getByRole("link", { name: "Explore this node" }).click();
  await expect(page).toHaveURL(/document_id=\d+/);
  await page.locator(".edge-proof summary").click();
  await expect(page.locator(".edge-proof code")).toContainText(/[0-9a-f]{64}/);
  await expect(
    page.getByRole("link", { name: "Original source" }),
  ).toHaveAttribute("href", /^https:\/\//);
});

test("header controls share height and alignment across languages on mobile", async ({
  page,
}) => {
  await page.setViewportSize({ width: 375, height: 812 });
  await page.goto("/graph");
  for (const locale of ["zh", "ja", "en"]) {
    await page.locator(".language-switch").selectOption(locale);
    await expect(page.locator("html")).toHaveAttribute("lang", locale);
    const [a, b] = await Promise.all([
      page.locator(".language-control").boundingBox(),
      page.locator(".theme-control").boundingBox(),
    ]);
    expect(a!.height).toEqual(b!.height);
    expect(a!.y).toEqual(b!.y);
    expect(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
    ).toBe(true);
  }
  await page.getByRole("button", { name: "Use dark theme" }).click();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
});
