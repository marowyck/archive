import { expect, type Page, test } from "@playwright/test";
import path from "node:path";
import { check, createWorkspace, FIXTURES, register } from "./helpers";

const hasModel = Boolean(process.env.ARCHIVE_E2E_MODEL);

/** Answers of the API, written by hand: they let the page be tested without a language model. */
async function serveGraph(page: Page) {
  const people = Array.from({ length: 24 }, (_, i) => ({ id: `p${i}`, name: `Keeper ${i + 1}`, kind: "person", mentions: 1, documents: 1 }));
  const nodes = [
    { id: "light", name: "Corvane Rock Lighthouse", kind: "project", mentions: 9, documents: 2 },
    { id: "merrin", name: "Tobias Merrin", kind: "person", mentions: 4, documents: 1 },
    { id: "rock", name: "Corvane Rock", kind: "place", mentions: 6, documents: 2 },
    ...people,
  ];
  const edges = [
    { id: "r1", source: "light", target: "merrin", kind: "developed_by", evidence: 1 },
    { id: "r2", source: "light", target: "rock", kind: "located_in", evidence: 2 },
    ...people.map((p, i) => ({ id: `k${i}`, source: p.id, target: i % 2 ? "rock" : "light", kind: "belongs_to", evidence: 1 })),
  ];
  const quote = { document_id: "d", title: "Engineering report", document_kind: "pdf", version_id: "v", page: 1, start: 10, end: 60, quote: "It was designed by the engineer Tobias Merrin." };
  await page.route("**/graph/status", (route) =>
    route.fulfill({ json: { automatic: false, average_ms: 9000, documents: [{ id: "d", title: "Engineering report", kind: "pdf", done: 8, waiting: 0, failed: 0, error: "" }] } }),
  );
  await page.route(/\/graph(\?.*)?$/, (route) => {
    if (route.request().resourceType() === "document" || !route.request().url().includes("/api/")) return route.fallback();
    const suspected = route.request().url().includes("suspected=true") ? [{ source: "merrin", target: "rock", passages: 3 }] : [];
    return route.fulfill({ json: { total: nodes.length, nodes, edges, suspected } });
  });
  await page.route("**/entities?q=*", (route) => route.fulfill({ json: [nodes[1]] }));
  await page.route("**/entities/merrin", (route) =>
    route.fulfill({
      json: { ...nodes[1], names: ["tobias merrin"], mentions: [quote], relations: [{ id: "r1", kind: "developed_by", outgoing: false, entity: nodes[0], evidence: 1 }] },
    }),
  );
  await page.route("**/entities/light", (route) =>
    route.fulfill({ json: { ...nodes[0], names: ["corvane rock lighthouse"], mentions: [quote], relations: [{ id: "r1", kind: "developed_by", outgoing: true, entity: nodes[1], evidence: 1 }] } }),
  );
  await page.route("**/relations/r1", (route) => route.fulfill({ json: { id: "r1", kind: "developed_by", source: nodes[0], target: nodes[1], evidence: [quote] } }));
}

test("a workspace without a graph explains what one is", async ({ page }) => {
  await register(page);
  await createWorkspace(page, "Empty");
  await page.goto(`${page.url()}/graph`);
  await expect(page.getByText("No document was read for the graph yet")).toBeVisible();
  await page.getByRole("button", { name: "Choose documents" }).click();
  await expect(page.getByText("This workspace has no indexed documents yet.")).toBeVisible();
  await expect(page.getByRole("dialog").getByRole("button", { name: "Read documents" })).toBeDisabled();
  await check(page, "graph-empty");
});

test("explore a graph with its evidence", async ({ page }) => {
  await register(page);
  await createWorkspace(page, "Lighthouse", "Sky", "Beacon");
  await serveGraph(page);
  await page.goto(`${page.url()}/graph`);
  await expect(page.getByRole("img", { name: /A graph of 27 entities and 26 lines/ })).toBeVisible();
  await check(page, "graph");

  await test.step("an entity and the sentence that proves a relation", async () => {
    await page.getByLabel("Find an entity").fill("merrin");
    await page.getByRole("button", { name: /Tobias Merrin/ }).click();
    await expect(page.getByRole("heading", { name: "Tobias Merrin" })).toBeVisible();
    await expect(page).toHaveURL(/entity=merrin/);
    await page.getByText("developed", { exact: true }).click();
    await expect(page.getByRole("link", { name: /designed by the engineer/ }).first()).toHaveAttribute("href", /version=v&at=10-60/);
    await check(page, "graph-entity");
    await page.getByRole("button", { name: "Go to Corvane Rock Lighthouse" }).click();
    await expect(page.getByRole("heading", { name: "Corvane Rock Lighthouse" })).toBeVisible();
    await page.getByRole("button", { name: "All entities" }).click();
  });

  await test.step("suspected relations are only drawn on request", async () => {
    await page.getByLabel("Show suspected relations").check();
    await expect(page.getByRole("img", { name: /and 27 lines/ })).toBeVisible();
  });

  await test.step("grouping makes it smaller", async () => {
    await page.getByLabel("Group what is tightly joined").check();
    await expect(page.getByRole("img", { name: /A graph of [2-4] entities/ })).toBeVisible();
    await check(page, "graph-grouped");
  });
});

test("read documents with a real model", async ({ page }) => {
  test.skip(!hasModel, "no language model");
  test.setTimeout(240_000);
  await register(page);
  await createWorkspace(page, "Lighthouse", "Sky", "Beacon");
  const base = page.url();
  await page.goto(`${base}/library`);
  await page.getByRole("button", { name: "Add documents" }).click();
  await page.getByLabel("Files").setInputFiles([path.join(FIXTURES, "farol-pt.txt")]);
  await expect(page.getByText("Added", { exact: true })).toHaveCount(1);
  await page.getByRole("button", { name: "Close" }).click();
  await expect(page.locator("tbody").getByText("Indexed")).toHaveCount(1, { timeout: 60_000 });
  await page.goto(`${base}/graph`);
  await page.getByRole("button", { name: "Choose documents" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Read 1 document" }).click();
  await expect(page.getByRole("status").filter({ hasText: "Reading" })).toBeVisible();
  await expect(page.getByRole("img", { name: /A graph of/ })).toBeVisible({ timeout: 200_000 });
  await page.getByRole("complementary", { name: "Details" }).getByRole("listitem").first().getByRole("button").click();
  await page.getByRole("complementary", { name: "Details" }).getByRole("link").first().click();
  await expect(page.locator("mark").first()).toBeInViewport({ timeout: 20_000 });
});
