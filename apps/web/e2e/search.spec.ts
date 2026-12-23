import { expect, test } from "@playwright/test";
import path from "node:path";
import { check, createWorkspace, FIXTURES, register } from "./helpers";

test("find a passage and open it at its place", async ({ page }) => {
  await register(page);
  await createWorkspace(page, "Lighthouse", "Mint", "Beacon");
  const base = page.url();
  await page.goto(`${base}/library`);
  await page.getByRole("button", { name: "Add documents" }).click();
  await page.getByLabel("Files").setInputFiles(["corvane-report.pdf", "maintenance-handbook.docx", "farol-pt.txt"].map((f) => path.join(FIXTURES, f)));
  await expect(page.getByText("Added", { exact: true })).toHaveCount(3);
  await page.getByRole("button", { name: "Close" }).click();
  await expect(page.locator("tbody").getByText("Indexed")).toHaveCount(3, { timeout: 60_000 });

  await test.step("the overview counts what is really there", async () => {
    await page.goto(base);
    await expect(page.getByText("tokens on average")).toBeVisible();
    await check(page, "overview");
    await page.getByLabel("Search the workspace").fill("how many failures in 1974");
    await page.getByRole("button", { name: "Search" }).click();
  });

  await test.step("results explain themselves", async () => {
    const first = page.getByRole("listitem").filter({ hasText: "Corvane Rock Lighthouse: engineering report" }).first();
    await expect(first).toContainText("page 3 / Corvane Rock Lighthouse / 5. Reliability");
    await page.getByRole("button", { name: "Explain this ranking" }).click();
    await expect(page.getByRole("img", { name: "How the two rankings were joined" })).toBeVisible();
    await check(page, "search");
    await page.getByRole("button", { name: "Words", exact: true }).click();
    await expect(page).toHaveURL(/mode=keyword/);
  });

  await test.step("an exact phrase", async () => {
    await page.getByLabel("Search the workspace").fill('"battery bank of 48 volts"');
    await page.getByRole("button", { name: "Search", exact: true }).click();
    await expect(page.getByRole("status").first()).toContainText("1 passage in 1 document");
    await page.getByRole("link", { name: /battery bank of 48 volts/ }).click();
    await expect(page.locator("[data-highlight]").first()).toBeInViewport({ timeout: 20_000 });
    await page.getByRole("tab", { name: "Passages" }).click();
    await expect(page.getByText(/passages, structural strategy/)).toBeVisible();
    await check(page, "passages");
  });

  await test.step("split in another way and rebuild", async () => {
    await page.goto(`${base}/settings`);
    await page.getByLabel("Split documents").selectOption("fixed");
    await page.getByLabel("Largest passage, in tokens").fill("64");
    await page.getByLabel("Repeated between passages").fill("8");
    await page.getByRole("button", { name: "Save index settings" }).click();
    await expect(page.getByText("3 documents use earlier settings")).toBeVisible();
    await check(page, "index-settings");
    await page.getByRole("button", { name: "Rebuild index" }).click();
    await page.getByRole("dialog").getByRole("button", { name: "Rebuild index" }).click();
    await expect(page.getByRole("dialog")).toHaveCount(0);
    await expect(async () => {
      await page.reload();
      await expect(page.getByText(/multilingual-e5-small/)).toBeVisible();
      await expect(page.getByText(/earlier settings/)).toHaveCount(0, { timeout: 500 });
    }).toPass({ timeout: 40_000 });
  });
});
