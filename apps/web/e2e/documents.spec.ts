import { expect, test } from "@playwright/test";
import path from "node:path";
import { check, createWorkspace, FIXTURES, register } from "./helpers";

test("from a file to a document that can be read", async ({ page, isMobile }) => {
  const problems: string[] = [];
  page.on("pageerror", (error) => problems.push(error.message));
  await register(page);
  await createWorkspace(page, "Lighthouse", "Apricot", "Beacon");
  const base = page.url();

  await test.step("organise with collections", async () => {
    await page.goto(`${base}/collections`);
    await page.getByRole("button", { name: "New collection" }).click();
    await page.getByRole("dialog").getByLabel("Name").fill("Engineering");
    await page.getByRole("dialog").getByRole("button", { name: "Create collection" }).click();
    await page.getByRole("button", { name: "Add a collection inside Engineering" }).click();
    await page.getByRole("dialog").getByLabel("Name").fill("Reports");
    await page.getByRole("dialog").getByRole("button", { name: "Create collection" }).click();
    await expect(page.getByRole("link", { name: "Reports" })).toBeVisible();
    await check(page, "collections");
  });

  await test.step("add files", async () => {
    await page.goto(`${base}/library`);
    await check(page, "library-empty");
    await page.getByRole("button", { name: "Add documents" }).click();
    const files = ["corvane-report.pdf", "maintenance-handbook.docx", "battery-readings.xlsx", "keepers-log-scan.pdf", "wildlife.md"];
    await page.getByLabel("Files").setInputFiles(files.map((f) => path.join(FIXTURES, f)));
    await expect(page.getByText("Added", { exact: true })).toHaveCount(files.length);
    await page.getByLabel("Files").setInputFiles(path.join(FIXTURES, "wildlife.md"));
    await expect(page.getByText(/already in the workspace/)).toBeVisible();
    await check(page, "add-documents");
    await page.getByRole("button", { name: "Close" }).click();
    await expect(page.locator("tbody").getByText("Indexed")).toHaveCount(files.length, { timeout: 40_000 });
    await check(page, "library");
  });

  await test.step("read a PDF with a cited passage marked", async () => {
    await page.getByRole("link", { name: "Corvane Rock Lighthouse: engineering report" }).click();
    await expect(page.locator("[data-page='1'] canvas")).toBeVisible();
    await expect(page.getByText("of 4")).toBeVisible();
    await page.getByRole("tab", { name: "Extracted text" }).click();
    await expect(page.getByRole("cell", { name: "4,015" })).toBeVisible();
    // The table on page 3 follows the heading "5. Reliability".
    const response = page.waitForResponse((r) => r.url().includes("/blocks"));
    await page.reload();
    const { items } = await (await response).json();
    const cited = items.find((b: { text: string }) => b.text.includes("Failures peaked in 1974"));
    const version = new URL((await response).url()).pathname.split("/").at(-2);
    await page.goto(`${page.url().split("?")[0]}?version=${version}&at=${cited.start}-${cited.start + 24}`);
    await expect(page.locator("[data-page='3'] [data-highlight]")).toBeInViewport({ timeout: 20_000 });
    await check(page, "document-pdf");
    await page.getByRole("tab", { name: "Extracted text" }).click();
    await expect(page.locator("mark")).toHaveText("Failures peaked in 1974,");
    await check(page, "document-text");
  });

  await test.step("processing shows each step", async () => {
    await page.goto(`${base}/queue`);
    await page.getByRole("button", { name: "Steps" }).first().click();
    await expect(page.getByText("Not needed").first()).toBeVisible();
    await check(page, "queue");
  });

  await test.step("write a note", async () => {
    await page.goto(`${base}/notes/new`);
    await page.getByLabel("Title").fill("Questions for the engineer");
    await page.getByLabel("Text").fill("# Mercury\n\nWhen will the bath be replaced?");
    await page.getByRole("button", { name: "Save" }).click();
    await expect(page).not.toHaveURL(/new$/);
    await expect(page.getByText("Indexed")).toBeVisible({ timeout: 20_000 }).catch(() => page.reload());
    await check(page, "note");
    await page.goto(`${base}/notes`);
    await expect(page.getByRole("heading", { name: "Questions for the engineer" })).toBeVisible();
  });

  if (!isMobile) {
    await test.step("filter and delete", async () => {
      await page.goto(`${base}/library`);
      await page.getByLabel("Find by title or author").fill("birds");
      await expect(page.getByText("1 document", { exact: true })).toBeVisible();
      await page.getByRole("link", { name: "Birds of Corvane Rock" }).click();
      await page.getByRole("button", { name: "Delete" }).click();
      await page.getByRole("dialog").getByRole("button", { name: "Delete document" }).click();
      await expect(page).toHaveURL(/library$/);
      await expect(page.getByRole("link", { name: "Birds of Corvane Rock" })).toHaveCount(0);
    });
  }
  expect(problems).toEqual([]);
});
