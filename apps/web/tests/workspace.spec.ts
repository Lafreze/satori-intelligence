import { test, expect } from "@playwright/test";
test.beforeEach(async ({ page, baseURL }) => {
  if (process.env.E2E_OWNER_PASSWORD) {
    const response = await page.request.post("/admin/login", {
      form: { password: process.env.E2E_OWNER_PASSWORD },
      headers: { Origin: baseURL! },
      maxRedirects: 0,
    });
    expect(response.status()).toBe(303);
  }
});

test("open a sourced record from the brief", async ({ page }) => {
  await page.goto("/");
  await expect(
    page.getByRole("heading", { name: "Intelligence brief" }),
  ).toBeVisible();
  const title = await page.locator(".feature h2").innerText();
  await page.locator(".feature-footer a").click();
  await expect(
    page.getByRole("heading", { level: 1, name: title }),
  ).toBeVisible();
  await expect(
    page.getByRole("link", { name: /Open original on/ }),
  ).toHaveAttribute(
    "href",
    /^https:\/\/(arxiv\.org|github\.com|huggingface\.co|openai\.com|blog\.google|www\.microsoft\.com)\//,
  );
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

test("inspect repository observations and persist knowledge notes", async ({
  page,
}) => {
  await page.goto("/repositories");
  await page.locator(".paper-row h3 a").first().click();
  await expect(
    page.getByRole("heading", { name: "Repository observations" }),
  ).toBeVisible();
  const title = await page.locator("h1").innerText();
  await page.getByRole("button", { name: "Save to collection" }).click();
  await page.getByLabel("Research notes").fill("Review this repository");
  await page.getByLabel("Tags, separated by commas").fill("review, code");
  await page.getByRole("button", { name: "Save notes" }).click();
  await expect(page.getByRole("status")).toHaveText("Saved to collection.");
  await page.getByRole("link", { name: "Knowledge", exact: true }).click();
  await page.getByRole("link", { name: title, exact: true }).click();
  await expect(page.getByLabel("Research notes")).toHaveValue(
    "Review this repository",
  );
  await page.getByRole("button", { name: "Remove from collection" }).click();
  await expect(
    page.getByRole("button", { name: "Save to collection" }),
  ).toBeVisible();
  await page.goto("/search?source=rss");
  await expect(page.locator(".paper-row h3 a").first()).toBeVisible();
});

test("inspect analytics across date windows", async ({ page }) => {
  await page.goto("/analytics");
  await expect(
    page.getByRole("heading", { name: "Collection quality" }),
  ).toBeVisible();
  await page.getByRole("link", { name: "7 days", exact: true }).click();
  await expect(page).toHaveURL(/days=7/);
  await expect(page.getByRole("link", { name: "7 days" })).toHaveAttribute(
    "aria-current",
    "page",
  );
  await expect(
    page.getByRole("heading", { name: "Publications in the index" }),
  ).toBeVisible();
});

test("compare retrieval modes in the scoped index", async ({ page }) => {
  await page.goto("/search");
  await page.getByLabel("Search records").fill("memory retrieval");
  await page.getByLabel("Data source").selectOption("arxiv");
  await page.getByRole("button", { name: "Search", exact: true }).click();
  await expect(page.locator(".section-head")).toContainText(
    "Semantic coverage",
  );
  await expect(page.locator(".paper-row").first()).toContainText("Full text #");
  await page.getByLabel("Retrieval method").selectOption("semantic");
  await page.getByRole("button", { name: "Search", exact: true }).click();
  await expect(page.locator(".paper-row").first()).toContainText("Semantic #");
  await expect(page.locator(".paper-list")).not.toContainText("Full text #");
});

test("submit a project and follow a verified excerpt", async ({ page }) => {
  await page.goto("/research");
  await page
    .getByLabel("Research question")
    .fill("How do agents retrieve information from memory?");
  await page
    .getByRole("combobox", { name: "Source", exact: true })
    .selectOption("arxiv");
  await page.getByLabel("Evidence limit").fill("2");
  await page.getByRole("button", { name: "Start research" }).click();
  await expect(page).toHaveURL(/\/research\/\d+$/);
  await expect(
    page.getByRole("heading", { name: "Research report" }),
  ).toBeVisible({ timeout: 20000 });
  const source = page.locator(".evidence").first();
  await expect(source.locator("blockquote")).not.toBeEmpty();
  await expect(
    source.getByRole("link", { name: "Open original" }),
  ).toHaveAttribute("href", /^https:\/\/arxiv.org\/abs\//);
  await source.locator("summary").click();
  await expect(source.getByText("Raw SHA-256")).toBeVisible();
  await page
    .getByRole("link", { name: "Run again with these settings" })
    .click();
  await expect(page.getByLabel("Research question")).toHaveValue(
    "How do agents retrieve information from memory?",
  );
});

test("owner can pause and restore weekly collection", async ({ page }) => {
  await page.goto("/admin");
  const cadence = page.getByLabel("Frequency");
  await expect(cadence).toHaveValue("weekly");
  await expect(page.getByRole("button", { name: "Run now" })).toBeEnabled();
  await cadence.selectOption("manual");
  await page.getByRole("button", { name: "Save schedule" }).click();
  await expect(page.getByText("Schedule saved")).toBeVisible();
  await expect(cadence).toHaveValue("manual");
  await page.reload();
  await expect(cadence).toHaveValue("manual");
  await cadence.selectOption("weekly");
  await expect(page.getByLabel("Day of week")).toHaveValue("0");
  await expect(page.getByLabel("Japan time (JST)")).toHaveValue("22:40");
  await page.getByRole("button", { name: "Save schedule" }).click();
  await expect(page.getByText("Schedule saved")).toBeVisible();
});
