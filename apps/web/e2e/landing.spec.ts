import { expect, test } from "@playwright/test";
import { check } from "./helpers";
import landing from "../src/data/landing.json" with { type: "json" };

test("the first page shows what a real run answered", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1 })).toContainText(/ask the page/i);
  await check(page, "landing");

  const music = landing.questions.find((q) => q.question.includes("music"))!;
  await page.getByRole("button", { name: music.question }).click();
  await expect(page.getByRole("button", { name: music.question })).toHaveAttribute("aria-pressed", "true");
  await expect(page.locator("mark")).toHaveText(music.citations[0].quote);

  for (const link of await page.getByRole("navigation", { name: "Sections" }).getByRole("link").all()) {
    const target = (await link.getAttribute("href"))!;
    await expect(page.locator(target)).toHaveCount(1);
  }
  await page.getByRole("link", { name: "Create an account" }).first().click();
  await expect(page).toHaveURL(/register/);
});

test("every quotation of the first page is in its place", () => {
  for (const { statements, citations } of landing.questions)
    for (const statement of statements) for (const number of statement.citations) expect(citations.some((c) => c.number === number && c.quote.length > 10)).toBe(true);
});
