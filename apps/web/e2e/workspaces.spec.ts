import { expect, test } from "@playwright/test";
import { check, createWorkspace, register } from "./helpers";

test("landing page", async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  await check(page, "landing");
});

test("signed-out visitors are sent to sign in and come back", async ({ page }) => {
  await page.goto("/account");
  await expect(page).toHaveURL(/\/login\?next=%2Faccount/);
  await page.getByLabel("Email").fill("nobody@example.com");
  await page.getByLabel("Password").fill("not-the-password");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.locator("main").getByRole("alert")).toBeVisible();
  await check(page, "login");
});

test("create, share and delete a workspace", async ({ page, browser }) => {
  await register(page);
  await check(page, "workspaces-empty");
  await createWorkspace(page, "University", "Mint", "Lattice");
  await check(page, "workspace");
  await page.getByRole("link", { name: "Settings" }).last().click();
  await page.getByLabel("Description").fill("Courses and papers");
  await page.getByRole("button", { name: "Save", exact: true }).click();
  await expect(page.getByText("Workspace saved")).toBeVisible();
  await page.getByRole("button", { name: "Create link" }).click();
  const link = await page.getByLabel("Invitation link").inputValue();
  await check(page, "workspace-settings");

  await test.step("a new person joins with the link", async () => {
    const guest = await (await browser.newContext()).newPage();
    await guest.goto(link);
    await expect(guest).toHaveURL(/login/);
    await guest.getByRole("link", { name: "Create an account" }).click();
    await guest.getByLabel("Name").fill("Guest");
    await guest.getByLabel("Email").fill(`guest-${Date.now()}@example.com`);
    await guest.getByLabel("Password").fill("correct horse battery");
    await guest.getByRole("button", { name: "Create account" }).click();
    await guest.getByRole("button", { name: "Join" }).click();
    await expect(guest.getByRole("heading", { level: 1, name: "University" })).toBeVisible();
    await expect(guest.getByRole("main").getByRole("link", { name: "Settings" })).toHaveCount(0);
  });

  await page.getByRole("button", { name: "Delete workspace" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Delete workspace" }).click();
  await expect(page.getByText("No workspaces yet")).toBeVisible();
});
