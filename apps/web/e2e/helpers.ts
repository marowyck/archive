import AxeBuilder from "@axe-core/playwright";
import { expect, type Page, test } from "@playwright/test";
import { mkdirSync } from "node:fs";
import path from "node:path";

export const ROOT = path.resolve(__dirname, "../../..");
export const FIXTURES = path.join(ROOT, "fixtures/documents");
const SHOTS = process.env.ARCHIVE_SHOTS;

/** Accessible, no sideways scrolling, and a picture when ARCHIVE_SHOTS names a folder. */
export async function check(page: Page, name: string) {
  await expect(page).toHaveTitle(/Archive/); // it arrives a moment after the page changes
  const { violations } = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21aa"]).analyze();
  expect.soft(violations.map((v) => `${v.id}: ${v.nodes[0].html}`), `${name} is accessible`).toEqual([]);
  const overflow = await page.evaluate(() => {
    const main = document.querySelector("main") ?? document.body;
    return Math.max(document.documentElement.scrollWidth - window.innerWidth, main.scrollWidth - main.clientWidth);
  });
  expect.soft(overflow, `${name} fits the screen`).toBeLessThanOrEqual(0);
  if (SHOTS) {
    mkdirSync(SHOTS, { recursive: true });
    await page.screenshot({ path: path.join(SHOTS, `${test.info().project.name}-${name}.png`) });
  }
}

export async function register(page: Page, name = "Test Person") {
  const email = `e2e-${test.info().project.name}-${Date.now()}-${Math.random().toString(36).slice(2, 7)}@example.com`;
  await page.goto("/register");
  await page.getByLabel("Name").fill(name);
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill("correct horse battery");
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page.getByRole("heading", { name: "Workspaces" })).toBeVisible();
  return email;
}

export async function createWorkspace(page: Page, name: string, color = "Lavender", mark = "Orbit") {
  await page.getByRole("button", { name: "New workspace" }).click();
  const dialog = page.getByRole("dialog");
  await dialog.getByLabel("Name").fill(name);
  await dialog.getByRole("radio", { name: color }).check({ force: true });
  await dialog.getByRole("radio", { name: mark }).check({ force: true });
  await dialog.getByRole("button", { name: "Create workspace" }).click();
  await expect(page.getByRole("heading", { level: 1, name })).toBeVisible();
}
