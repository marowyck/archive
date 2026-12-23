"use client";

import { useMemo, useState } from "react";
import { arrange, draw, ENTITY_KINDS, pairKey, type Picture, RELATION_KINDS } from "@/lib/graph";
import { cn, plural } from "@/lib/utils";
import { EntityMark } from "../micro/entity-mark";
import { landing } from "./data";

const { graph, sentences } = landing;
const names = new Map(graph.nodes.map((n) => [n.id, n]));
const joined = new Set(sentences.flatMap((s) => [s.source, s.target]));
// The model that made this graph read one sentence wrong, and hiding it would hide the point.
const WRONG = sentences.findIndex((s) => s.kind === "developed_by" && names.get(s.target)?.name === "Jacquard");

/** The graph that a local model read from Lovelace's first note, with the sentence of each relation. */
export function Relations() {
  const [chosen, setChosen] = useState(Math.max(0, WRONG));
  const { picture, at } = useMemo(() => {
    const picture = draw({ ...graph, nodes: graph.nodes.filter((n) => joined.has(n.id)), suspected: [] }, [], new Set());
    return { picture, at: place(picture) };
  }, []);
  const now = sentences[chosen];
  const line = pairKey(now.source, now.target);
  const kinds = [...new Set([...joined].map((id) => names.get(id)!.kind))];
  return (
    <div className="grid border lg:grid-cols-[minmax(0,1.6fr)_minmax(0,1fr)]">
      <figure className="flex min-w-0 flex-col border-b lg:border-b-0 lg:border-r">
        <svg viewBox="0 0 900 640" className="block w-full" role="img" aria-label={`A graph with ${plural(picture.nodes.length, "entity", "entities")} and ${plural(sentences.length, "relation")}`}>
          <defs>
            <pattern id="grid" width="40" height="40" patternUnits="userSpaceOnUse">
              <path d="M40 0H0v40" fill="none" className="stroke-line" strokeWidth="0.600" />
            </pattern>
          </defs>
          <rect width="900" height="640" fill="url(#grid)" />
          {picture.lines.map(({ id, source, target }) => {
            const [a, b] = [at.get(source)!, at.get(target)!];
            const active = pairKey(source, target) === line;
            return <path key={id} d={`M${a[0]} ${a[1]}L${b[0]} ${b[1]}`} className={active ? "flow stroke-apricot" : "stroke-edge"} strokeWidth={active ? 2.4 : 1.2} />;
          })}
          {picture.nodes.map((node) => {
            const [x, y] = at.get(node.id)!;
            const active = node.id === now.source || node.id === now.target;
            return (
              <g key={node.id}>
                <circle cx={x} cy={y} r={active ? 22 : 16} fill="var(--color-ground)" stroke={node.color} strokeWidth="1.200" strokeDasharray={active ? undefined : "2 4"} />
                <circle cx={x} cy={y} r="7" fill={node.color} />
                <text x={x} y={y + 42} textAnchor="middle" className={cn("font-mono text-[17px]", active ? "fill-ink" : "fill-muted")} stroke="var(--color-ground)" strokeWidth="6" paintOrder="stroke">
                  {node.label}
                </text>
              </g>
            );
          })}
        </svg>
        <figcaption className="mt-auto flex flex-wrap gap-x-5 gap-y-1 border-t px-4 py-3 text-[11px] text-muted">
          {kinds.map((kind) => (
            <span key={kind} className="flex items-center gap-1.5">
              <EntityMark kind={kind} className="size-2.5" />
              {ENTITY_KINDS[kind].name}
            </span>
          ))}
          <span>Note A, by Ada Lovelace, read by {landing.questions[0].model}</span>
        </figcaption>
      </figure>
      <div className="flex min-w-0 flex-col">
        <div aria-live="polite" className="border-b p-5 sm:p-7">
          <blockquote key={chosen} className="develop reading border-l-2 border-apricot pl-4 text-[17px] leading-relaxed">
            {now.text}
          </blockquote>
          {chosen === WRONG && <p className="mt-4 text-muted">The model read this one wrong: Jacquard devised the cards, not the engine. The sentence is how you notice.</p>}
        </div>
        <ul className="text-xs">
          {sentences.map((s, i) => (
            <li key={i} className="border-b last:border-0">
              <button type="button" aria-pressed={i === chosen} onClick={() => setChosen(i)} className={cn("w-full px-5 py-2.5 text-left", i === chosen ? "bg-raised text-ink" : "text-muted hover:text-ink")}>
                {names.get(s.source)!.name} <span className="text-lavender">{RELATION_KINDS[s.kind][0]}</span> {names.get(s.target)!.name}
              </button>
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
}

/** Fits the places of the app's own layout into the drawing. */
function place(picture: Picture) {
  const spots = [...arrange(picture, new Map())];
  const scale = (axis: "x" | "y", from: number, to: number) => {
    const all = spots.map(([, p]) => p[axis]);
    const low = Math.min(...all);
    return (value: number) => Math.round(from + ((value - low) / (Math.max(...all) - low || 1)) * (to - from));
  };
  const x = scale("x", 130, 770);
  const y = scale("y", 50, 560);
  return new Map(spots.map(([id, p]) => [id, [x(p.x), y(p.y)] as const]));
}
