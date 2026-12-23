import { describe, expect, it } from "vitest";
import { arrange, draw, findGroups, join } from "@/lib/graph";
import type { GraphData, RelationKind } from "@/lib/types";

const node = (id: string, mentions = 1) => ({ id, name: id.toUpperCase(), kind: "person" as const, mentions, documents: 1 });
const edge = (source: string, target: string, kind: RelationKind = "developed_by") => ({ id: `${source}-${kind}-${target}`, source, target, kind, evidence: 1 });

function data(nodes: string[], edges: ReturnType<typeof edge>[], suspected: GraphData["suspected"] = []): GraphData {
  return { total: nodes.length, nodes: nodes.map((id) => node(id)), edges, suspected };
}

/** Two triangles joined by one line. */
const TWO = data(["a", "b", "c", "x", "y", "z"], [edge("a", "b"), edge("b", "c"), edge("a", "c"), edge("x", "y"), edge("y", "z"), edge("x", "z"), edge("c", "x")]);

describe("the picture of a graph", () => {
  it("has one line for each pair, with every relation in its label", () => {
    const { lines } = draw(data(["a", "b"], [edge("a", "b"), edge("a", "b", "belongs_to")]), [], new Set());
    expect(lines).toHaveLength(1);
    expect(lines[0]).toMatchObject({ source: "a", target: "b", label: "developed by, belongs to", arrow: true, weight: 2 });
  });

  it("has no arrow when relations go both ways", () => {
    const { lines } = draw(data(["a", "b"], [edge("a", "b"), edge("b", "a")]), [], new Set());
    expect(lines[0].arrow).toBe(false);
  });

  it("marks what is only suspected, unless a document states it", () => {
    const pairs = [
      { source: "a", target: "b", passages: 3 },
      { source: "b", target: "c", passages: 2 },
    ];
    const { lines } = draw(data(["a", "b", "c"], [edge("a", "b")], pairs), [], new Set());
    expect(lines.map((line) => line.suspected)).toEqual([false, true]);
  });

  it("closes groups into one node and opens them again", () => {
    const groups = findGroups(TWO);
    expect(groups.map((group) => group.members)).toEqual([
      ["a", "b", "c"],
      ["x", "y", "z"],
    ]);
    const closed = draw(TWO, groups, new Set());
    expect(closed.nodes.map((n) => n.label)).toEqual(["C and 2 more", "X and 2 more"]);
    expect(closed.lines).toHaveLength(1);
    expect(draw(TWO, groups, new Set([groups[0].id])).nodes).toHaveLength(4);
  });

  it("gives the same groups and places every time", () => {
    expect(findGroups(TWO)).toEqual(findGroups(TWO));
    const picture = draw(TWO, [], new Set());
    const places = arrange(picture, new Map());
    expect(places).toEqual(arrange(picture, new Map()));
    expect([...places.values()].every(({ x, y }) => Number.isFinite(x) && Number.isFinite(y))).toBe(true);
  });

  it("keeps what has no line around what is joined", () => {
    const places = arrange(draw(data(["a", "b", "c", "p", "q", "r"], [edge("a", "b"), edge("b", "c")]), [], new Set()), new Map());
    const far = (id: string) => {
      const inside = ["a", "b", "c"].map((name) => places.get(name)!);
      const [x, y] = [inside.reduce((sum, p) => sum + p.x, 0) / 3, inside.reduce((sum, p) => sum + p.y, 0) / 3];
      return Math.hypot(places.get(id)!.x - x, places.get(id)!.y - y);
    };
    expect(Math.min(...["p", "q", "r"].map(far))).toBeGreaterThan(Math.max(...["a", "b", "c"].map(far)));
  });

  it("joins an expanded neighbourhood without repeating anything", () => {
    const more = data(["b", "n"], [edge("b", "n"), edge("a", "b")]);
    const all = join(TWO, more, undefined);
    expect(all.nodes).toHaveLength(7);
    expect(all.edges).toHaveLength(8);
  });

  it("arranges a thousand entities in a moment", () => {
    const names = Array.from({ length: 1000 }, (_, i) => `n${i}`);
    const large = data(names, names.slice(1).map((id, i) => edge(id, names[Math.floor(i / 3)])));
    const start = performance.now();
    const groups = findGroups(large);
    expect(arrange(draw(large, groups, new Set()), new Map()).size).toBeLessThan(80);
    arrange(draw(large, [], new Set()), new Map());
    expect(performance.now() - start).toBeLessThan(8000);
  });
});
