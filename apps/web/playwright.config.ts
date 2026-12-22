import { defineConfig, devices } from "@playwright/test";

/** Runs against a full Archive, by default the one started by `docker compose up`. */
export default defineConfig({
  testDir: "e2e",
  timeout: 90_000,
  expect: { timeout: 10_000 },
  workers: process.env.CI ? 2 : 3,
  reporter: [["list"]],
  use: { baseURL: process.env.ARCHIVE_URL ?? "http://localhost:3200", screenshot: "only-on-failure" },
  projects: [
    { name: "desktop", use: { ...devices["Desktop Chrome"], viewport: { width: 1440, height: 900 } } },
    { name: "mobile", use: { ...devices["Pixel 7"] } },
  ],
});
