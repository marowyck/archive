"use client";

import dynamic from "next/dynamic";
import { usePathname, useSearchParams } from "next/navigation";
import { useEffect, useMemo, useState } from "react";
import { query, useApi } from "@/lib/api";
import { flatten } from "@/lib/documents";
import { draw, ENTITY_KINDS, findGroups, join, RELATION_KINDS } from "@/lib/graph";
import type { Collection, EntityKind, GraphData, GraphStatus, RelationKind } from "@/lib/types";
import { cn, formatNumber, plural } from "@/lib/utils";
import { useWorkspace } from "@/lib/workspace";
import { EntityMark } from "../micro/entity-mark";
import { Button } from "../ui/button";
import { Check, Select } from "../ui/field";
import { Empty, Failure, Loading, PageHeader } from "../ui/panel";
import { EntityList, EntityPanel, PairPanel } from "./graph-panels";
import { ReadDocuments, ReadingProgress } from "./graph-reading";

const GraphCanvas = dynamic(() => import("./graph-canvas").then((m) => m.GraphCanvas), { ssr: false });
const NAMES = ["kind", "relation", "collection", "document", "around", "suspected", "entity"] as const;
type Name = (typeof NAMES)[number];

/** Above this size the graph opens in groups, because separate names would not be readable. */
const CROWDED = 80;

export function GraphPage() {
  const { api: path, canEdit } = useWorkspace();
  const params = useSearchParams();
  const pathname = usePathname();
  const values = Object.fromEntries(NAMES.map((name) => [name, params.get(name) ?? ""])) as Record<Name, string>;
  // Straight to the address bar: the page has nothing to ask from the server when a filter changes.
  const set = (changes: Partial<Record<Name, string>>) => window.history.replaceState(null, "", pathname + query({ ...values, ...changes }));

  const { entity, ...filters } = values;
  const status = useApi<GraphStatus>(`${path}/graph/status`, { refreshInterval: (s) => (s?.documents.some((d) => d.waiting) ? 3000 : 0) });
  const graph = useApi<GraphData>(`${path}/graph${query(filters)}`, { keepPreviousData: true });
  const passages = status.data?.documents.reduce((sum, d) => sum + d.done, 0);
  const { mutate: readAgain } = graph;
  useEffect(() => void readAgain(), [passages, readAgain]);
  const [reading, setReading] = useState(false);

  const read = status.data?.documents.filter((d) => d.done > 0).length ?? 0;
  const failure = graph.error ?? status.error;
  return (
    <>
      <PageHeader title="Graph" description={graph.data && graph.data.total > 0 && `${plural(graph.data.total, "entity", "entities")} from ${plural(read, "document")}`}>
        {canEdit && <Button onClick={() => setReading(true)}>Read documents</Button>}
      </PageHeader>
      {status.data && <ReadingProgress status={status.data} />}
      {failure && <Failure message={failure.message} onRetry={() => (graph.mutate(), status.mutate())} />}
      {!graph.data && !graph.error && <Loading />}
      {graph.data && status.data && read === 0 && (
        <Empty title="No document was read for the graph yet">
          <p>A language model reads each passage and lists the people, places and ideas in it, and what joins them. Archive keeps only what it finds again in the text, with the sentence.</p>
          {canEdit && (
            <Button variant="primary" onClick={() => setReading(true)}>
              Choose documents
            </Button>
          )}
        </Empty>
      )}
      {graph.data && read > 0 && (
        <>
          <Filters values={values} set={set} />
          <Explorer key={JSON.stringify(filters)} data={graph.data} entity={entity} around={values.around} suspected={values.suspected} set={set} />
        </>
      )}
      <ReadDocuments open={reading} onOpenChange={setReading} status={status.data} />
    </>
  );
}

function Filters({ values, set }: { values: Record<Name, string>; set: (changes: Partial<Record<Name, string>>) => void }) {
  const { api: path } = useWorkspace();
  const collections = useApi<Collection[]>(`${path}/collections`).data;
  const [suspected, setSuspected] = useState(values.suspected === "true"); // the address changes a moment later
  return (
    <div className="mb-4 flex flex-wrap items-center gap-2">
      <Select aria-label="Kind of entity" value={values.kind} onChange={(e) => set({ kind: e.target.value })} className="w-auto">
        <option value="">All kinds</option>
        {(Object.keys(ENTITY_KINDS) as EntityKind[]).map((kind) => (
          <option key={kind} value={kind}>
            {ENTITY_KINDS[kind].name}
          </option>
        ))}
      </Select>
      <Select aria-label="Kind of relation" value={values.relation} onChange={(e) => set({ relation: e.target.value })} className="w-auto">
        <option value="">All relations</option>
        {(Object.keys(RELATION_KINDS) as RelationKind[]).map((kind) => (
          <option key={kind} value={kind}>
            {RELATION_KINDS[kind][0]}
          </option>
        ))}
      </Select>
      {collections && collections.length > 0 && (
        <Select aria-label="Collection" value={values.collection} onChange={(e) => set({ collection: e.target.value })} className="w-auto max-w-52">
          <option value="">All collections</option>
          {flatten(collections).map((c) => (
            <option key={c.id} value={c.id}>
              {"\u2003".repeat(c.depth) + c.name}
            </option>
          ))}
        </Select>
      )}
      <Check
        label="Show suspected relations"
        checked={suspected}
        onChange={(e) => {
          setSuspected(e.target.checked);
          set({ suspected: e.target.checked ? "true" : "" });
        }}
      />
      {(values.around || values.document) && (
        <Button size="sm" onClick={() => set({ around: "", document: "" })}>
          Back to the whole graph
        </Button>
      )}
    </div>
  );
}

interface ExplorerProps {
  data: GraphData;
  entity: string;
  around: string;
  suspected: string;
  set: (changes: Partial<Record<Name, string>>) => void;
}

function Explorer({ data: first, entity, around, suspected, set }: ExplorerProps) {
  const { api: path } = useWorkspace();
  const [expanded, setExpanded] = useState<string[]>([]);
  const [pair, setPair] = useState<[string, string]>();
  const [grouped, setGrouped] = useState(first.nodes.length > CROWDED);
  const [open, setOpen] = useState<ReadonlySet<string>>(new Set());

  // Neighbours that were asked for stay on the screen, together with an entity opened from a link.
  const wanted = [...new Set([...expanded, ...(entity && !first.nodes.some((n) => n.id === entity) ? [entity] : [])])];
  const more = useApi<GraphData>(wanted.length ? `${path}/graph${query({ around: wanted.at(-1), suspected })}` : null);
  const [kept, setKept] = useState<GraphData[]>([]);
  if (more.data && !kept.includes(more.data)) setKept([...kept, more.data]);

  const data = useMemo(() => join(first, ...kept), [first, kept]);
  const groups = useMemo(() => (grouped ? findGroups(data) : []), [data, grouped]);
  const picture = useMemo(() => draw(data, groups, open), [data, groups, open]);
  const selected = useMemo(() => pair ?? (entity ? [entity] : []), [pair, entity]);

  function choose(id: string) {
    setPair(undefined);
    if (id.startsWith("group:")) return setOpen(new Set([...open, id]));
    const group = groups.find((g) => !open.has(g.id) && g.members.includes(id));
    if (group) setOpen(new Set([...open, group.id]));
    set({ entity: id });
  }

  function choosePair(source: string, target: string) {
    const group = [source, target].find((id) => id.startsWith("group:"));
    if (group) return choose(group);
    set({ entity: "" });
    setPair([source, target]);
  }

  function clear() {
    setPair(undefined);
    if (entity) set({ entity: "" });
  }

  return (
    <div className="grid grid-cols-1 border lg:h-[calc(100dvh-15rem)] lg:min-h-[34rem] lg:grid-cols-[minmax(0,1fr)_23rem]">
      <div className="flex min-w-0 flex-col max-lg:h-[62dvh]">
        <div className="min-h-0 flex-1">
          <GraphCanvas picture={picture} selected={selected} onNode={choose} onLine={choosePair} onNothing={clear} />
        </div>
        <div className="flex flex-wrap items-center gap-x-4 gap-y-2 border-t px-3 py-2 text-[11px] text-muted">
          <Check
            label="Group what is tightly joined"
            checked={grouped}
            onChange={(e) => {
              setGrouped(e.target.checked);
              setOpen(new Set());
            }}
          />
          {open.size > 0 && (
            <Button size="sm" variant="quiet" onClick={() => setOpen(new Set())}>
              Close groups
            </Button>
          )}
          <ul className="ml-auto flex flex-wrap gap-x-3 gap-y-1" aria-label="Legend">
            {[...new Set(data.nodes.map((n) => n.kind))].map((kind) => (
              <li key={kind} className="flex items-center gap-1.5">
                <EntityMark kind={kind} className="size-2.5" />
                {ENTITY_KINDS[kind].name}
              </li>
            ))}
          </ul>
        </div>
      </div>
      <aside aria-label="Details" className={cn("min-h-0 min-w-0 overflow-y-auto border-t bg-panel lg:border-l lg:border-t-0")}>
        {pair ? (
          <PairPanel key={pair.join()} pair={pair} data={data} onEntity={choose} onClose={clear} />
        ) : entity ? (
          <EntityPanel
            key={entity}
            id={entity}
            around={around === entity}
            expanded={expanded.includes(entity)}
            onExpand={() => setExpanded([...expanded, entity])}
            onFocus={() => set({ around: entity, entity })}
            onEntity={choose}
            onClose={clear}
          />
        ) : (
          <EntityList data={data} onEntity={choose} />
        )}
      </aside>
      {first.total > first.nodes.length && (
        <p className="border-t px-3 py-2 text-[11px] text-muted lg:col-span-2">
          Showing the {formatNumber(first.nodes.length)} most mentioned of {formatNumber(first.total)} entities. Search or filter to reach the others.
        </p>
      )}
    </div>
  );
}
