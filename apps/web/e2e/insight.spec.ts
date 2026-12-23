import { expect, type Page, test } from "@playwright/test";
import { check, createWorkspace, register } from "./helpers";

const SURVEY = "The survey of 2022 counted 1,240 pairs of storm petrels on the rock.";
const REPORT = "The survey of 2022 counted 1,900 pairs of storm petrels on the rock.";
const POWER = "The battery bank has a voltage of 48 volts and feeds the drive motors of the lamp.";

/** Notes are the fastest documents to index. Returns the address of the workspace. */
async function workspaceWithNotes(page: Page, notes: [string, string][]) {
  await register(page);
  await createWorkspace(page, "Lighthouse", "Sky", "Beacon");
  const address = page.url();
  const id = address.split("/").at(-1);
  const token = (await (await page.request.get("/api/v1/auth/me")).json()).csrf_token;
  const send = async (method: "post" | "put", path: string, data: object) => {
    const reply = await page.request[method](`/api/v1/workspaces/${id}${path}`, { data, headers: { "x-csrf-token": token } });
    expect(reply.ok(), await reply.text()).toBe(true);
    return reply.json();
  };
  const ids: string[] = [];
  for (const [title, content] of notes) ids.push((await send("post", "/notes", { title, content })).id);
  const ready = async () => {
    const { items } = await (await page.request.get(`/api/v1/workspaces/${id}/documents`)).json();
    return items.every((d: { current_id: string | null; latest: { id: string; status: string } }) => d.latest.status === "completed" && d.current_id === d.latest.id);
  };
  await expect.poll(ready, { timeout: 60_000 }).toBe(true);
  return { address, ids, send, ready };
}

test("versions are compared and related documents show their passages", async ({ page }) => {
  const { address, ids, send, ready } = await workspaceWithNotes(page, [
    ["Survey", `${SURVEY}\n\nIt was written by hand.\n\n${POWER}`],
    ["Report", REPORT],
  ]);
  await page.goto(`${address}/documents/${ids[0]}`);
  await page.getByRole("button", { name: "See 1 similar passage" }).click();
  await expect(page.getByRole("dialog").getByText(REPORT)).toBeVisible();
  await check(page, "related");
  await page.keyboard.press("Escape");
  await expect(page.getByRole("tab", { name: "Changes" })).toHaveCount(0);

  await send("put", `/notes/${ids[0]}`, { title: "Survey", content: `${SURVEY.replace("1,240", "1,310")}\n\n${POWER}` });
  await expect.poll(ready, { timeout: 60_000 }).toBe(true);
  await page.reload();
  await page.getByRole("tab", { name: "Changes" }).click();
  await expect(page.locator("del").first()).toHaveText("1,240");
  await expect(page.locator("ins").first()).toHaveText("1,310");
  await expect(page.getByText("It was written by hand.")).toBeVisible();
  await check(page, "changes");
});

test("a question set is evaluated and compared", async ({ page }) => {
  const { address } = await workspaceWithNotes(page, [
    ["Survey", SURVEY],
    ["Power", POWER],
  ]);
  await page.goto(`${address}/quality`);
  await expect(page.getByText("No question set yet")).toBeVisible();
  await page.getByRole("button", { name: "New question set" }).click();
  await page.getByLabel("Name").fill("Basics");
  await page.getByRole("button", { name: "Create question set" }).click();
  await page.getByRole("button", { name: "Add question" }).click();
  const dialog = page.getByRole("dialog");
  await dialog.getByLabel("Question", { exact: true }).fill("What is the voltage of the batteries?");
  await dialog.getByLabel("Document with the answer").selectOption("Power");
  await dialog.getByLabel("Words that answer it").fill("a voltage of 50 volts");
  await dialog.getByRole("button", { name: "Add question" }).click();
  await expect(dialog.getByText("These words are not in Power")).toBeVisible();
  await dialog.getByLabel("Words that answer it").fill("a voltage of 48 volts");
  await dialog.getByRole("button", { name: "Add question" }).click();
  await expect(dialog).toHaveCount(0);

  for (const name of ["As it is", "Reread"]) {
    await page.getByRole("button", { name: "Run evaluation" }).click();
    await page.getByLabel("Name (optional)").fill(name);
    if (name === "Reread") await page.getByLabel("Put the first passages in order").check();
    await page.getByRole("dialog").getByRole("button", { name: "Run evaluation" }).click();
    await expect(page.getByRole("dialog")).toHaveCount(0);
    await expect(page.getByRole("columnheader", { name }).getByText(/^\d+s$/)).toBeVisible({ timeout: 60_000 });
  }
  await expect(page.getByRole("row", { name: /^Recall/ }).getByText("1.00")).toHaveCount(2);
  await check(page, "quality");
  await page.getByRole("button", { name: "Questions" }).first().click();
  await expect(page.getByText("The expected passage was number 1.")).toBeVisible();
  await check(page, "quality-questions");
});

test("discover shows subjects, entities and contradictions", async ({ page }) => {
  const { address } = await workspaceWithNotes(page, [
    ["Survey", SURVEY],
    ["Report", REPORT],
    ["Third count", SURVEY.replace("2022", "2023")],
  ]);
  await page.goto(`${address}/discover`);
  await expect(page.getByRole("heading", { name: "Subjects" })).toBeVisible();
  await expect(page.getByText("Nothing yet. This list comes from the")).toBeVisible();
  await check(page, "discover-new");

  // Answers of the API, written by hand: contradictions need a language model.
  const side = { document_kind: "md", version_id: "v", page: null, start: 0, end: 10 };
  await page.route("**/recurring", (route) => route.fulfill({ json: [{ id: "e", name: "Corvane Rock", kind: "place", documents: 3, passages: 9 }] }));
  await page.route("**/contradictions", (route) =>
    route.fulfill({
      json: {
        waiting: 0, done: 4, failed: 0, error: "",
        items: [{ id: "c", model: "test-model", explanation: "They give different counts for the same survey.", sides: [{ ...side, document_id: "a", title: "Survey", quote: "1,240 pairs of storm petrels" }, { ...side, document_id: "b", version_id: "w", title: "Report", quote: "1,900 pairs of storm petrels" }] }],
      },
    }),
  );
  await page.reload();
  await expect(page.getByText("They give different counts for the same survey.")).toBeVisible();
  await expect(page.getByRole("link", { name: /Corvane Rock/ })).toBeVisible();
  await check(page, "discover");
});
