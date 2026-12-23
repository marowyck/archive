import { describe, expect, it } from "vitest";
import { boxesOn, flatten, overlap, parseSpan, place } from "@/lib/documents";
import type { Block, Collection } from "@/lib/types";

const block = (start: number, end: number, extra: Partial<Block> = {}): Block => ({ id: start, position: 0, kind: "paragraph", level: 0, text: "x".repeat(end - start), page: 1, location: "", section: [], rows: null, lines: [], start, end, ...extra });

describe("spans", () => {
  it("reads only well-formed ranges", () => {
    expect(parseSpan("10-25")).toEqual({ start: 10, end: 25 });
    for (const bad of [null, "", "25-10", "5-5", "a-b", "-1-4"]) expect(parseSpan(bad)).toBeNull();
  });

  it("finds the part of a block that is cited", () => {
    expect(overlap(block(100, 150), { start: 120, end: 400 })).toEqual({ start: 20, end: 50 });
    expect(overlap(block(100, 150), { start: 150, end: 160 })).toBeNull();
  });

  it("paints only the lines of the citation, on their own page", () => {
    const lines = [
      { start: 0, end: 10, page: 1, box: [0, 0, 1, 0.1] as [number, number, number, number] },
      { start: 11, end: 20, page: 1, box: [0, 0.1, 1, 0.2] as [number, number, number, number] },
      { start: 21, end: 30, page: 2, box: [0, 0, 1, 0.1] as [number, number, number, number] },
    ];
    const blocks = [block(50, 80, { lines })];
    expect(boxesOn(1, blocks, { start: 62, end: 80 })).toEqual([[0, 0.1, 1, 0.2]]);
    expect(boxesOn(2, blocks, { start: 62, end: 80 })).toEqual([[0, 0, 1, 0.1]]);
    expect(boxesOn(1, blocks, null)).toEqual([]);
  });
});

it("never invents a page", () => {
  expect(place({ page: null, location: "" }, "docx")).toBe("");
  expect(place({ page: 2, location: "speaker notes" }, "pptx")).toBe("slide 2, speaker notes");
});

it("puts each collection after its parent", () => {
  const make = (id: string, parent_id: string | null): Collection => ({ id, parent_id, name: id, description: "", documents: 0 });
  const tree = flatten([make("child", "root"), make("other", null), make("root", null), make("leaf", "child")]);
  expect(tree.map((c) => [c.id, c.depth])).toEqual([["other", 0], ["root", 0], ["child", 1], ["leaf", 2]]);
});
