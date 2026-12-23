import { expect, test } from "@playwright/test";
import { check, createWorkspace, FIXTURES, register } from "./helpers";
import path from "node:path";

test("analytics counts what happened and explains a search", async ({ page }) => {
  await register(page);
  await createWorkspace(page, "Lighthouse", "Sky", "Beacon");
  const address = page.url();
  await page.goto(`${address}/analytics`);
  await expect(page.getByText("No document was processed in this period.")).toBeVisible();
  await check(page, "analytics-empty");

  await page.goto(`${address}/library`);
  await page.getByRole("button", { name: "Add documents" }).first().click();
  await page.getByLabel("Files", { exact: true }).setInputFiles(path.join(FIXTURES, "corvane-report.pdf"));
  await page.getByRole("button", { name: "Close" }).click();
  await expect(page.locator("tbody").getByText("Indexed")).toHaveCount(1, { timeout: 60_000 });
  await page.goto(`${address}/search?q=how+many+failures+were+there+in+1974`);
  await expect(page.getByText(/Failures peaked/).first()).toBeVisible();

  await page.goto(`${address}/analytics`);
  await expect(page.getByRole("heading", { name: "Time to process a document" })).toBeVisible();
  const chart = page.getByRole("group", { name: /^Searches for each day/ });
  await chart.focus();
  await page.keyboard.press("ArrowLeft");
  await expect(page.locator("figure", { has: chart })).toContainText("1");
  await page.getByText("Show these numbers as a table").click();
  await expect(page.getByRole("region", { name: "Use of each day" }).getByRole("row")).toHaveCount(31);
  await check(page, "analytics");
  await page.getByRole("button", { name: "how many failures were there in 1974" }).click();
  const dialog = page.getByRole("dialog");
  await expect(dialog.getByText(/by meaning with multilingual-e5-small/)).toBeVisible();
  await expect(dialog.getByText(/Meaning #1/)).toBeVisible();
  await check(page, "analytics-search");
});
