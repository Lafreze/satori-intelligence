import { test, expect } from "@playwright/test";

test("compare published results, inspect the source cell and change a baseline", async ({
  page,
}) => {
  await page.goto("/papers");
  await page.getByRole("link", { name: "Paper experiment comparison" }).click();
  const mmlu = page.getByRole("row").filter({
    has: page.getByRole("rowheader", { name: "MMLU", exact: true }),
  });
  await expect(mmlu).toContainText("Direct comparison unverified");
  await expect(
    mmlu.getByRole("link", { name: "78.4 ↗" }).last(),
  ).toHaveAttribute(
    "href",
    /^https:\/\/arxiv\.org\/html\/2412\.19437v1#S4\.T3\./,
  );
  await page.locator('select[name="lb"]').selectOption("Qwen1.5 72B");
  await page.getByRole("button", { name: "Update comparison" }).click();
  await expect(mmlu).toContainText("Qwen1.5 72B");
  await page.locator('input[name="right"]:visible').fill("2405.04434v1");
  await page.getByRole("button", { name: "Compare papers" }).click();
  await expect(
    page.getByRole("alert").filter({ hasText: "Choose two distinct papers." }),
  ).toBeVisible();
});

test("single paper links prepare a pair without extracting tables", async ({
  page,
}) => {
  await page.goto("/research/compare?left=2405.04434v1");
  await expect(page.locator('input[name="right"]:visible')).toHaveValue("");
  await expect(page.locator(".measurement")).toHaveCount(0);
  await page.locator('input[name="right"]:visible').fill("2412.19437v1");
  await page.getByRole("button", { name: "Compare papers" }).click();
  await expect(
    page.getByRole("rowheader", { name: "MMLU", exact: true }),
  ).toBeVisible();
});

test("crawler policy protects dynamic routes and keeps discovery open", async ({
  request,
}) => {
  const headers = { "user-agent": "ClaudeBot/1.0" };
  const robots = await request.get("/robots.txt");
  expect(await robots.text()).toContain("Disallow: /research");
  for (const route of [
    "/research/compare?left=2405.04434v1",
    "/graph?topic=agent-memory",
    "/search?q=memory",
  ]) {
    expect((await request.get(route, { headers })).status()).toBe(403);
  }
  expect((await request.get("/sota", { headers })).status()).toBe(200);
});
