import { expect, test } from "@playwright/test";
import path from "node:path";
import { check, createWorkspace, FIXTURES, register } from "./helpers";

// Needs a language model: ARCHIVE_E2E_MODEL=1 with ARCHIVE_AI_PROVIDER set in the server.
const hasModel = Boolean(process.env.ARCHIVE_E2E_MODEL);

test("without a model, the chat says how to add one", async ({ page }) => {
  test.skip(hasModel, "a language model is set up");
  await register(page);
  await createWorkspace(page, "Empty");
  await page.goto(`${page.url()}/chat`);
  await expect(page.getByText("No language model is set up")).toBeVisible();
  await check(page, "chat-without-model");
});

test("ask, follow a citation, and keep the conversation", async ({ page }) => {
  test.skip(!hasModel, "no language model");
  test.setTimeout(240_000);
  await register(page);
  await createWorkspace(page, "Lighthouse", "Mint", "Beacon");
  const base = page.url();
  await page.goto(`${base}/library`);
  await page.getByRole("button", { name: "Add documents" }).click();
  await page.getByLabel("Files").setInputFiles(["corvane-report.pdf", "wildlife.md"].map((f) => path.join(FIXTURES, f)));
  await expect(page.getByText("Added", { exact: true })).toHaveCount(2);
  await page.getByRole("button", { name: "Close" }).click();
  await expect(page.locator("tbody").getByText("Indexed")).toHaveCount(2, { timeout: 60_000 });

  await test.step("a proven answer", async () => {
    await page.goto(`${base}/chat`);
    await check(page, "chat-empty");
    await page.getByLabel("Question").fill("How many failures were there in 1974, and why?");
    await page.getByRole("button", { name: "Ask" }).click();
    await expect(page.getByText("Checking quotations")).toBeVisible();
    await expect(page.getByRole("complementary", { name: "Sources" })).toBeVisible({ timeout: 90_000 });
    await expect(page).toHaveURL(/chat\?c=/);
    await check(page, "chat");
  });

  const conversation = page.url();
  await test.step("the citation opens the page of the document", async () => {
    await page.getByRole("link", { name: /^Source 1: Corvane Rock/ }).click();
    await expect(page).toHaveURL(/\/documents\/.*at=\d+-\d+/);
    await expect(page.locator("[data-highlight]").first()).toBeInViewport({ timeout: 20_000 });
  });

  await test.step("a question without an answer", async () => {
    await page.goto(conversation);
    await page.getByLabel("Question").fill("Who won the 1998 football world cup?");
    await page.keyboard.press("Enter");
    await expect(page.getByText("Not enough evidence")).toBeVisible({ timeout: 90_000 });
    await check(page, "chat-insufficient");
  });

  await test.step("feedback, scope, rename and delete", async () => {
    await page.getByRole("button", { name: "Bad answer" }).first().click();
    await page.getByLabel("Comment (optional)").fill("Too short");
    await page.getByRole("button", { name: "Send" }).click();
    await expect(page.getByRole("button", { name: "Bad answer" }).first()).toHaveAttribute("aria-pressed", "true");
    await page.getByRole("button", { name: "All documents" }).click();
    await page.getByLabel("Birds of Corvane Rock").check();
    await check(page, "chat-scope");
    await page.getByRole("button", { name: "Save" }).click();
    await expect(page.getByRole("button", { name: "Only 1 source" })).toBeVisible();
    await page.getByRole("button", { name: "Rename" }).click();
    await page.getByLabel("Title").fill("Cable failures");
    await page.getByRole("button", { name: "Save" }).click();
    await expect(page.getByRole("heading", { level: 1, name: "Cable failures" })).toBeVisible();
    const download = page.waitForEvent("download");
    await page.getByRole("link", { name: "Export" }).click();
    expect((await download).suggestedFilename()).toBe("Cable failures.md");
    await page.getByRole("button", { name: "Delete" }).click();
    await page.getByRole("button", { name: "Delete conversation" }).click();
    await expect(page.getByRole("heading", { name: "Ask your documents" })).toBeVisible();
  });
});
