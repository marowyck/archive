import { MultiDirectedGraph, UndirectedGraph } from "graphology";
import louvain from "graphology-communities-louvain";
import forceAtlas2 from "graphology-layout-forceatlas2";
import type { EntityKind, GraphData, GraphNode, RelationKind } from "./types";

export type Shape = "circle" | "square" | "triangle" | "diamond";

/** Who and where in sky, what in lavender, when in grey. The shape tells the rest. */
export const ENTITY_KINDS: Record<EntityKind, { name: string; shape: Shape; color: string }> = {
  person: { name: "Person", shape: "circle", color: "#8dbce8" },
  organization: { name: "Organization", shape: "square", color: "#8dbce8" },
  place: { name: "Place", shape: "triangle", color: "#8dbce8" },
  project: { name: "Project", shape: "diamond", color: "#8dbce8" },
  technology: { name: "Technology", shape: "square", color: "#b3a5e6" },
  concept: { name: "Concept", shape: "circle", color: "#b3a5e6" },
  event: { name: "Event", shape: "diamond", color: "#b3a5e6" },
  publication: { name: "Publication", shape: "triangle", color: "#b3a5e6" },
  date: { name: "Date", shape: "circle", color: "#a8a1c0" },
};

/** Read from the source to the target, and the other way round. */
export const RELATION_KINDS: Record<RelationKind, [string, string]> = {
  developed_by: ["developed by", "developed"],
  belongs_to: ["belongs to", "includes"],
  depends_on: ["depends on", "is needed by"],
  located_in: ["located in", "is the place of"],
  cites: ["cites", "cited by"],
  complements: ["complements", "complemented by"],
  contradicts: ["contradicts", "contradicted by"],
  application_of: ["application of", "applied in"],
  evolution_of: ["evolution of", "evolved into"],
  related_to: ["related to", "related to"],
};

export interface Group {
  id: string;
  name: string;
  members: string[];
}

export interface Line {
  id: string;
  source: string;
  target: string;
  label: string;
  arrow: boolean;
  suspected: boolean;
  weight: number;
}

export interface Picture {
  nodes: { id: string; label: string; shape: Shape; color: string; size: number; group: boolean }[];
  lines: Line[];
}

export function join(...parts: (GraphData | undefined)[]): GraphData {
  const nodes = new Map<string, GraphNode>();
  const edges = new Map<string, GraphData["edges"][number]>();
  const suspected = new Map<string, GraphData["suspected"][number]>();
  let total = 0;
  for (const part of parts) {
    if (!part) continue;
    total = Math.max(total, part.total);
    for (const node of part.nodes) if (!nodes.has(node.id)) nodes.set(node.id, node);
    for (const edge of part.edges) if (!edges.has(edge.id)) edges.set(edge.id, edge);
    for (const pair of part.suspected) suspected.set(pairKey(pair.source, pair.target), pair);
  }
  return { total, nodes: [...nodes.values()], edges: [...edges.values()], suspected: [...suspected.values()] };
}

const GOLDEN = 2.399963; // turning by the golden angle spreads points evenly

const mean = (values: number[]) => values.reduce((a, b) => a + b, 0) / (values.length || 1);

export const pairKey = (a: string, b: string) => (a < b ? `${a}|${b}` : `${b}|${a}`);

/** Entities that are tightly joined, found with the Louvain method. The same graph gives the same groups. */
export function findGroups(data: GraphData): Group[] {
  const graph = new UndirectedGraph();
  data.nodes.forEach((node) => graph.addNode(node.id));
  for (const { source, target } of data.edges) if (source !== target) graph.mergeEdge(source, target);
  if (graph.size === 0) return [];
  let seed = 7;
  const rng = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  const members = new Map<number, GraphNode[]>();
  const communities = louvain(graph, { rng });
  for (const node of data.nodes) {
    const list = members.get(communities[node.id]) ?? [];
    members.set(communities[node.id], [...list, node]);
  }
  return [...members.values()]
    .filter((list) => list.length > 2)
    .map((list) => {
      const main = list.reduce((a, b) => (graph.degree(b.id) > graph.degree(a.id) ? b : a));
      return { id: `group:${main.id}`, name: main.name, members: list.map((node) => node.id) };
    });
}

/** What the canvas draws: closed groups become one node, and each pair has one line. */
export function draw(data: GraphData, groups: Group[], open: ReadonlySet<string>): Picture {
  const place = new Map(data.nodes.map((node) => [node.id, node.id]));
  const closed = groups.filter((group) => !open.has(group.id));
  for (const group of closed) for (const id of group.members) place.set(id, group.id);

  const nodes: Picture["nodes"] = data.nodes
    .filter((node) => place.get(node.id) === node.id)
    .map((node) => {
      const { shape, color } = ENTITY_KINDS[node.kind];
      return { id: node.id, label: node.name, shape, color, size: 5 + 2.5 * Math.sqrt(node.mentions), group: false };
    });
  for (const { id, name, members } of closed)
    nodes.push({ id, label: `${name} and ${members.length - 1} more`, shape: "circle", color: "#6a6286", size: 12 + 2.5 * Math.sqrt(members.length), group: true });

  const lines = new Map<string, Line & { kinds: Set<string> }>();
  for (const edge of data.edges) {
    const [source, target] = [place.get(edge.source), place.get(edge.target)];
    if (!source || !target || source === target) continue;
    const id = pairKey(source, target);
    const line = lines.get(id) ?? { id, source, target, label: "", arrow: true, suspected: false, weight: 0, kinds: new Set() };
    line.kinds.add(RELATION_KINDS[edge.kind][0]);
    line.arrow &&= line.source === source && edge.kind !== "related_to";
    line.weight += edge.evidence;
    line.label = source.startsWith("group:") || target.startsWith("group:") ? "" : [...line.kinds].join(", ");
    lines.set(id, line);
  }
  for (const pair of data.suspected) {
    const [source, target] = [place.get(pair.source), place.get(pair.target)];
    if (!source || !target || source === target || lines.has(pairKey(source, target))) continue;
    const id = pairKey(source, target);
    lines.set(id, { id, source, target, label: "", arrow: false, suspected: true, weight: pair.passages, kinds: new Set() });
  }
  return { nodes, lines: [...lines.values()].map((line) => ({ ...line, kinds: undefined })) };
}

/**
 * Places for every node. Those that were already on the screen start where they were. Nodes without
 * lines go around the others: inside, they would push apart what is joined.
 */
export function arrange(picture: Picture, before: ReadonlyMap<string, { x: number; y: number }>) {
  const graph = new MultiDirectedGraph();
  const joined = new Set(picture.lines.flatMap(({ source, target }) => [source, target]));
  const loose = picture.nodes.filter(({ id }) => !joined.has(id));
  picture.nodes.filter(({ id }) => joined.has(id)).forEach(({ id, size }, i) => {
    const angle = i * GOLDEN;
    const radius = 10 * Math.sqrt(i + 1);
    const start = before.get(id) ?? { x: radius * Math.cos(angle), y: radius * Math.sin(angle) };
    graph.addNode(id, { ...start, size });
  });
  picture.lines.forEach(({ id, source, target }) => graph.addEdgeWithKey(id, source, target));
  if (graph.order > 1)
    forceAtlas2.assign(graph, {
      iterations: graph.order > 400 ? 150 : 400,
      settings: { ...forceAtlas2.inferSettings(graph), gravity: 12, scalingRatio: 14, strongGravityMode: false, adjustSizes: false, barnesHutOptimize: graph.order > 300 },
    });
  const places = new Map(graph.mapNodes((id, { x, y }) => [id, { x: x as number, y: y as number }]));

  const all = [...places.values()];
  const middle = { x: mean(all.map((p) => p.x)), y: mean(all.map((p) => p.y)) };
  const reach = Math.max(10, ...all.map((p) => Math.hypot(p.x - middle.x, p.y - middle.y)));
  const inner = all.length ? 1.25 * reach : 0;
  const outer = Math.hypot(inner, reach * Math.max(0.6, Math.sqrt(loose.length / 60)));
  loose.forEach(({ id }, i) => {
    const radius = Math.sqrt(inner ** 2 + (outer ** 2 - inner ** 2) * ((i + 0.5) / loose.length)); // the same room for each
    places.set(id, { x: middle.x + radius * Math.cos(i * GOLDEN), y: middle.y + radius * Math.sin(i * GOLDEN) });
  });
  return places;
}
