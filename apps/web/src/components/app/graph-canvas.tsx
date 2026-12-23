"use client";

import { MultiDirectedGraph } from "graphology";
import { Minus, Plus, Scan } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import Sigma from "sigma";
import { extremityArrow, layerDashed, layerFill, pathLine, sdfCircle, sdfDiamond, sdfSquare, sdfTriangle } from "sigma/rendering";
import { arrange, type Picture } from "@/lib/graph";
import { Button } from "../ui/button";

const INK = "#ece8f7";
const FAINT = "#2b2739";
const LINE = "#6a6286";
const GROUND = "#0b0a10";

// In pixels. Sigma draws nothing when the gap is zero, so a solid line is one very long dash.
const DASHED = { dash: 6, gap: 5 };
const SOLID = { dash: 100_000, gap: 0.2 };

interface Props {
  picture: Picture;
  selected: string[];
  onNode: (id: string) => void;
  onLine: (source: string, target: string) => void;
  onNothing: () => void;
}

type Renderer = Sigma<Record<string, unknown>, Record<string, unknown>>;

export function GraphCanvas({ picture, selected, onNode, onLine, onNothing }: Props) {
  const container = useRef<HTMLDivElement>(null);
  const renderer = useRef<Renderer>(null);
  const places = useRef(new Map<string, { x: number; y: number }>());
  const handlers = useRef({ onNode, onLine, onNothing });
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    handlers.current = { onNode, onLine, onNothing };
  });

  useEffect(() => {
    if (!container.current) return;
    let sigma: Renderer;
    try {
      sigma = create(container.current);
    } catch {
      // Some browsers and virtual machines have no WebGL 2. The list beside the graph still works.
      const timer = setTimeout(() => setFailed(true));
      return () => clearTimeout(timer);
    }
    renderer.current = sigma;
    sigma.on("clickNode", ({ node }) => handlers.current.onNode(node));
    sigma.on("clickEdge", ({ edge }) => handlers.current.onLine(...(sigma.getGraph().extremities(edge) as [string, string])));
    sigma.on("clickStage", () => handlers.current.onNothing());
    return () => {
      renderer.current = null;
      sigma.kill();
    };
  }, []);

  useEffect(() => {
    const sigma = renderer.current;
    if (!sigma) return;
    const graph = new MultiDirectedGraph();
    places.current = arrange(picture, places.current);
    for (const { id, label, shape, color, size } of picture.nodes) graph.addNode(id, { ...places.current.get(id), label, shape, color, base: color, size });
    for (const { id, source, target, label, arrow, suspected, weight } of picture.lines)
      graph.addEdgeWithKey(id, source, target, { label, head: arrow ? "arrow" : "none", ...(suspected ? DASHED : SOLID), color: LINE, size: suspected ? 1.5 : Math.min(1.5 + weight * 0.3, 4) });
    sigma.setGraph(graph);
  }, [picture]);

  useEffect(() => {
    const graph = renderer.current?.getGraph();
    if (!graph) return;
    const chosen = selected.filter((id) => graph.hasNode(id));
    const pair = chosen.length === 2;
    const near = new Set(chosen.flatMap((id) => (pair ? [id] : [id, ...graph.neighbors(id)])));
    graph.updateEachNodeAttributes((id, attributes) => ({
      ...attributes,
      color: chosen.length === 0 || near.has(id) ? attributes.base : FAINT,
      labels: chosen.length === 0 ? "auto" : near.has(id) ? "visible" : "hidden",
    }));
    graph.updateEachEdgeAttributes((_, attributes, source, target) => {
      const lit = pair ? chosen.includes(source) && chosen.includes(target) : chosen.includes(source) || chosen.includes(target);
      return { ...attributes, color: chosen.length === 0 ? LINE : lit ? INK : FAINT, labels: lit ? "visible" : "hidden" };
    });
  }, [selected, picture]);

  const camera = () => renderer.current?.getCamera();
  return (
    <div className="relative size-full">
      <div ref={container} role="img" aria-label={`A graph of ${picture.nodes.length} entities and ${picture.lines.length} lines. The list beside it has the same entities.`} className="size-full" data-graph />
      {failed && <p className="absolute inset-0 grid place-items-center p-8 text-center text-muted">This browser cannot draw the graph, because WebGL 2 is not available. The list has everything.</p>}
      {!failed && (
        <div className="absolute bottom-3 left-3 flex gap-px border bg-panel">
          <Button variant="quiet" size="icon" aria-label="Zoom in" onClick={() => camera()?.zoomIn()}>
            <Plus />
          </Button>
          <Button variant="quiet" size="icon" aria-label="Zoom out" onClick={() => camera()?.zoomOut()}>
            <Minus />
          </Button>
          <Button variant="quiet" size="icon" aria-label="Show everything" onClick={() => camera()?.reset()}>
            <Scan />
          </Button>
        </div>
      )}
    </div>
  );
}

function create(container: HTMLElement): Renderer {
  const font = getComputedStyle(document.body).fontFamily;
  return new Sigma(new MultiDirectedGraph(), container, {
    settings: {
      allowInvalidContainer: true,
      itemSizesReference: "screen",
      enableEdgeEvents: true,
      edgePickingPadding: 6,
      renderEdgeLabels: true,
      labelDensity: 0.7,
      labelRenderedSizeThreshold: 7,
      stagePadding: 30,
      autoRescaleContent: "labels",
      minCameraRatio: 0.05,
      maxCameraRatio: 3,
      zoomDuration: 180,
    },
    primitives: {
      nodes: { shapes: [sdfCircle(), sdfSquare(), sdfTriangle(), sdfDiamond()], layers: [layerFill()], label: { color: INK } },
      edges: {
        paths: [pathLine()],
        extremities: [extremityArrow()],
        layers: [layerDashed({ dashSize: { attribute: "dash", mode: "pixels" }, gapSize: { attribute: "gap", mode: "pixels" } })],
        variables: { dash: { type: "number", default: SOLID.dash }, gap: { type: "number", default: SOLID.gap } },
        label: { color: INK },
      },
    },
    styles: {
      nodes: {
        x: { attribute: "x" },
        y: { attribute: "y" },
        size: { attribute: "size" },
        color: { attribute: "color" },
        shape: { attribute: "shape" },
        label: { attribute: "label" },
        labelColor: INK,
        labelSize: 12,
        labelFont: font,
        labelVisibility: { whenState: "isHovered", then: "visible", else: { attribute: "labels", defaultValue: "auto" } },
        cursor: "pointer",
        depth: { whenState: "isHovered", then: "topNodes", else: "nodes" },
      },
      edges: {
        size: { attribute: "size" },
        color: { attribute: "color" },
        head: { attribute: "head" },
        dash: { attribute: "dash" },
        gap: { attribute: "gap" },
        label: { attribute: "label" },
        labelColor: INK,
        labelSize: 10,
        labelFont: font,
        labelVisibility: { whenState: "isHovered", then: "visible", else: { attribute: "labels", defaultValue: "hidden" } },
        cursor: "pointer",
      },
      stage: { background: GROUND },
    },
  }) as unknown as Renderer;
}
