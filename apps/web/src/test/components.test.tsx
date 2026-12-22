import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { safeNext } from "@/components/app/auth-form";
import { WorkspaceForm } from "@/components/app/workspace-form";

describe("safeNext", () => {
  it.each(["//evil.example", "/\\evil.example", "https://evil.example", null])("refuses %s", (value) => {
    expect(safeNext(value)).toBe("/workspaces");
  });
  it("keeps paths inside the app", () => expect(safeNext("/w/1/library?q=a")).toBe("/w/1/library?q=a"));
});

describe("WorkspaceForm", () => {
  it("sends the chosen identity and shows a failure", async () => {
    const save = vi.fn().mockRejectedValue(new Error("Name is taken"));
    render(<WorkspaceForm action="Create" onSave={save} />);
    await userEvent.type(screen.getByLabelText("Name"), "Physics");
    await userEvent.click(screen.getByRole("radio", { name: "Sky" }));
    await userEvent.click(screen.getByRole("radio", { name: "Strata" }));
    await userEvent.click(screen.getByRole("button", { name: "Create" }));
    expect(save).toHaveBeenCalledWith({ name: "Physics", description: "", color: "sky", mark: "strata" });
    expect(await screen.findByRole("alert")).toHaveTextContent("Name is taken");
  });
});
