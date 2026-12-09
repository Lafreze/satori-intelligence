import { test, expect } from "@playwright/test";
test("open a sourced paper from the brief", async ({ page }) => {
  await page.goto("/");
  await expect(
    page.getByRole("heading", { name: "Intelligence brief" }),
  ).toBeVisible();
  await page.getByRole("link", { name: "Read paper" }).click();
  await expect(
    page.getByRole("heading", { name: "Author abstract" }),
  ).toBeVisible();
  await expect(
    page.getByRole("link", { name: "Open original on arXiv" }),
  ).toHaveAttribute("href", /^https:\/\/arxiv\.org\/abs\//);
});
test("search, filter and clear the index", async ({ page }) => {
  await page.goto("/papers");
  const subject = page.getByLabel("Research subject");
  await subject.selectOption({ index: 1 });
  await page.getByRole("button", { name: "Search", exact: true }).click();
  await expect(page.locator("article").first()).toBeVisible();
  await page.getByLabel("Search papers").fill("zz_no_matching_paper_271828");
  await page.getByRole("button", { name: "Search", exact: true }).click();
  await expect(page.getByText("No matching papers")).toBeVisible();
  await page.getByRole("link", { name: "Clear filters" }).click();
  await expect(page.locator("article").first()).toBeVisible();
});
test("persist the theme and inspect a run on mobile", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/");
  await page.getByRole("button", { name: "Use dark theme" }).click();
  await page.reload();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
  await page.getByRole("button", { name: "Toggle navigation" }).click();
  await page
    .getByRole("navigation")
    .getByRole("link", { name: "Ingestion runs" })
    .click();
  await page.locator("summary").first().click();
  await expect(page.getByText("Raw SHA-256").first()).toBeVisible();
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  ).toBeTruthy();
});
