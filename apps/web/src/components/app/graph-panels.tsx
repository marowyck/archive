"use client";

import { ArrowLeft, ArrowRight, ChevronRight, Search } from "lucide-react";
import Link from "next/link";
import { useDeferredValue, useState } from "react";
import { toast } from "sonner";
import { api, query, refresh, useApi } from "@/lib/api";
import { ENTITY_KINDS, RELATION_KINDS } from "@/lib/graph";
import type { DetailedEntity, DetailedRelation, EntityKind, EntityRef, GraphData, Quoted } from "@/lib/types";
import { formatNumber, plural } from "@/lib/utils";
import { useWorkspace } from "@/lib/workspace";
import { EntityMark } from "../micro/entity-mark";
import { KindIcon } from "../micro/kind-icon";
import { Button } from "../ui/button";
import { Dialog } from "../ui/dialog";
import { Field, FormError, Input, Select } from "../ui/field";
import { Failure, Loading } from "../ui/panel";
import { useAction } from "../ui/use-action";

type Found = EntityRef & { mentions: number };

function useFound(text: string) {
  const { api: path } = useWorkspace();
  const wanted = useDeferredValue(text.trim());
  return useApi<Found[]>(wanted ? `${path}/entities${query({ q: wanted })}` : null, { keepPreviousData: true }).data;
}

/** Everything in the graph as a list, for keyboards, screen readers and anyone who prefers one. */
export function EntityList({ data, onEntity }: { data: GraphData; onEntity: (id: string) => void }) {
  const [text, setText] = useState("");
  const [all, setAll] = useState(false);
  const found = useFound(text);
  const items: Found[] = text.trim() ? (found ?? []) : all ? data.nodes : data.nodes.slice(0, 60);
  return (
    <>
      <label className="sticky top-0 z-10 flex items-center gap-2 border-b bg-panel px-4 focus-within:border-lavender">
        <Search aria-hidden className="size-4 shrink-0 text-muted" />
        <input
          type="search"
          aria-label="Find an entity"
          placeholder="Find an entity"
          value={text}
          onChange={(e) => setText(e.target.value)}
          maxLength={100}
          className="h-12 min-w-0 flex-1 bg-transparent placeholder:text-muted focus:outline-none"
        />
      </label>
      {text.trim() && found?.length === 0 && <p className="p-4 text-muted">No entity has this name.</p>}
      <ul className="p-2">
        {items.map((entity) => (
          <li key={entity.id}>
            <button type="button" onClick={() => onEntity(entity.id)} className="flex w-full items-center gap-3 rounded-md px-2 py-1.5 text-left hover:bg-raised">
              <EntityMark kind={entity.kind} />
              <span className="min-w-0 flex-1 truncate">{entity.name}</span>
              <span className="text-[11px] text-muted" title={plural(entity.mentions, "passage")}>
                {formatNumber(entity.mentions)}
              </span>
            </button>
          </li>
        ))}
      </ul>
      {!text.trim() && data.nodes.length === 0 && <p className="px-4 pb-4 text-muted">Nothing matches these filters.</p>}
      {!text.trim() && !all && data.nodes.length > 60 && (
        <Button variant="quiet" className="mx-2 mb-4" onClick={() => setAll(true)}>
          Show all {formatNumber(data.nodes.length)}
        </Button>
      )}
    </>
  );
}

function PanelTop({ onClose, children }: { onClose: () => void; children?: React.ReactNode }) {
  return (
    <div className="sticky top-0 z-10 flex min-h-12 items-center justify-between gap-2 border-b bg-panel px-2">
      <Button variant="quiet" size="sm" onClick={onClose}>
        <ArrowLeft />
        All entities
      </Button>
      {children}
    </div>
  );
}

/** Words of a document, and the way to their place in it. */
function Quote({ item, long }: { item: Quoted; long?: boolean }) {
  const { page } = useWorkspace();
  return (
    <Link href={`${page}/documents/${item.document_id}${query({ version: item.version_id, at: `${item.start}-${item.end}` })}`} className="group block border-l-2 border-apricot py-0.5 pl-3">
      <span className={`reading block break-words text-[15px] leading-snug group-hover:underline ${long ? "line-clamp-6" : ""}`}>{item.quote}</span>
      <span className="mt-1 flex items-center gap-1.5 text-[11px] text-muted">
        <KindIcon kind={item.document_kind} className="size-3.5" />
        <span className="truncate">{item.title}</span>
        {item.page && <span className="shrink-0">page {item.page}</span>}
      </span>
    </Link>
  );
}

interface EntityPanelProps {
  id: string;
  around: boolean;
  expanded: boolean;
  onExpand: () => void;
  onFocus: () => void;
  onEntity: (id: string) => void;
  onClose: () => void;
}

export function EntityPanel({ id, around, expanded, onExpand, onFocus, onEntity, onClose }: EntityPanelProps) {
  const { api: path, canEdit } = useWorkspace();
  const { data, error, mutate } = useApi<DetailedEntity>(`${path}/entities/${id}`);
  const [editing, setEditing] = useState(false);
  const documents = data ? [...new Map(data.mentions.map((m) => [m.document_id, m])).values()] : [];
  return (
    <>
      <PanelTop onClose={onClose}>
        {canEdit && data && (
          <Button variant="quiet" size="sm" onClick={() => setEditing(true)}>
            Correct
          </Button>
        )}
      </PanelTop>
      {error && (
        <div className="p-4">
          <Failure message={error.message} onRetry={() => mutate()} />
        </div>
      )}
      {!data && !error && <Loading />}
      {data && (
        <div className="space-y-6 p-4">
          <header>
            <p className="flex items-center gap-2 text-xs text-muted">
              <EntityMark kind={data.kind} />
              {ENTITY_KINDS[data.kind].name}
            </p>
            <h2 className="display mt-1 break-words text-2xl leading-tight">{data.name}</h2>
            {data.names.length > 1 && <p className="mt-1 text-[11px] text-muted">Also written {data.names.filter((n) => n !== data.name.toLowerCase()).join(", ")}</p>}
            <div className="mt-3 flex flex-wrap gap-2">
              <Button size="sm" disabled={expanded || around} onClick={onExpand}>
                Add its neighbours
              </Button>
              <Button size="sm" disabled={around} onClick={onFocus}>
                Show only these
              </Button>
            </div>
          </header>
          <section>
            <h3 className="tag mb-2 text-muted">Relations stated by documents</h3>
            {data.relations.length === 0 && <p className="text-muted">None.</p>}
            <ul className="divide-y border-y empty:hidden">
              {data.relations.map((relation) => (
                <li key={relation.id}>
                  <details className="group/relation">
                    <summary className="flex cursor-pointer list-none items-start gap-2 py-2 hover:bg-raised [&::-webkit-details-marker]:hidden">
                      <ChevronRight aria-hidden className="mt-1 size-3 shrink-0 text-muted transition-transform group-open/relation:rotate-90" />
                      <span className="min-w-0 flex-1">
                        <span className="text-muted">{RELATION_KINDS[relation.kind][relation.outgoing ? 0 : 1]}</span> {relation.entity.name}
                      </span>
                      <span className="text-[11px] text-muted">{relation.evidence}</span>
                    </summary>
                    <Evidence id={relation.id}>
                      <Button size="sm" variant="quiet" onClick={() => onEntity(relation.entity.id)}>
                        <EntityMark kind={relation.entity.kind} />
                        Go to {relation.entity.name}
                      </Button>
                    </Evidence>
                  </details>
                </li>
              ))}
            </ul>
          </section>
          <section>
            <h3 className="tag mb-3 text-muted">
              Named in {plural(documents.length, "document")}
            </h3>
            <ul className="space-y-4">
              {data.mentions.map((mention) => (
                <li key={`${mention.version_id}${mention.start}`}>
                  <Quote item={mention} />
                </li>
              ))}
            </ul>
            {data.mentions.length === 50 && <p className="mt-3 text-[11px] text-muted">The first 50 passages.</p>}
          </section>
          <Correct entity={data} open={editing} onOpenChange={setEditing} onJoined={onEntity} />
        </div>
      )}
    </>
  );
}

function Evidence({ id, children }: { id: string; children?: React.ReactNode }) {
  const { api: path } = useWorkspace();
  const { data, error } = useApi<DetailedRelation>(`${path}/relations/${id}`);
  return (
    <div className="space-y-3 pb-3 pl-5">
      {error && <p role="alert">{error.message}</p>}
      {data?.evidence.map((item) => <Quote key={`${item.version_id}${item.start}`} item={item} />)}
      {children}
    </div>
  );
}

interface PairPanelProps {
  pair: [string, string];
  data: GraphData;
  onEntity: (id: string) => void;
  onClose: () => void;
}

/** What joins two entities: the relations that documents state, or the passages that name both. */
export function PairPanel({ pair, data, onEntity, onClose }: PairPanelProps) {
  const { api: path } = useWorkspace();
  const names = new Map(data.nodes.map((node) => [node.id, node]));
  const relations = data.edges.filter((edge) => pair.includes(edge.source) && pair.includes(edge.target));
  const shared = useApi<Quoted[]>(relations.length === 0 ? `${path}/entities/${pair[0]}/together/${pair[1]}` : null);
  return (
    <>
      <PanelTop onClose={onClose} />
      <div className="space-y-5 p-4">
        <ul className="space-y-1">
          {pair.map((id) => {
            const entity = names.get(id);
            return (
              entity && (
                <li key={id}>
                  <button type="button" onClick={() => onEntity(id)} className="display flex items-center gap-2 text-left text-xl hover:underline">
                    <EntityMark kind={entity.kind} />
                    {entity.name}
                  </button>
                </li>
              )
            );
          })}
        </ul>
        {relations.map((relation) => (
          <section key={relation.id}>
            <h3 className="mb-2 flex flex-wrap items-center gap-x-2">
              {names.get(relation.source)?.name}
              <span className="flex items-center gap-1 text-muted">
                {RELATION_KINDS[relation.kind][0]} <ArrowRight aria-hidden className="size-3" />
              </span>
              {names.get(relation.target)?.name}
            </h3>
            <Evidence id={relation.id} />
          </section>
        ))}
        {relations.length === 0 && (
          <section>
            <h3 className="font-medium">A suspicion, not a fact</h3>
            <p className="mb-4 mt-1 text-muted">No document states a relation between these two. They are named together in these passages.</p>
            {shared.error && <Failure message={shared.error.message} />}
            <ul className="space-y-4">
              {shared.data?.map((item) => (
                <li key={`${item.version_id}${item.start}`}>
                  <Quote item={item} long />
                </li>
              ))}
            </ul>
          </section>
        )}
      </div>
    </>
  );
}

function Correct({ entity, open, onOpenChange, onJoined }: { entity: DetailedEntity; open: boolean; onOpenChange: (open: boolean) => void; onJoined: (id: string) => void }) {
  const { api: path } = useWorkspace();
  const [text, setText] = useState("");
  const found = useFound(text)?.filter((other) => other.id !== entity.id);

  const save = useAction(async (form: FormData) => {
    await api.patch(`${path}/entities/${entity.id}`, { name: form.get("name"), kind: form.get("kind") });
    await refresh(`${path}/graph`, `${path}/entities`);
    onOpenChange(false);
  });
  const join = useAction(async (other: Found) => {
    await api.post(`${path}/entities/${entity.id}/merge`, { into: other.id });
    onOpenChange(false);
    onJoined(other.id);
    await refresh(`${path}/graph`, `${path}/entities/${other.id}`);
    toast.success(`${entity.name} is now part of ${other.name}.`);
  });

  return (
    <Dialog open={open} onOpenChange={onOpenChange} title={`Correct ${entity.name}`}>
      <form
        className="space-y-4"
        onSubmit={(event) => {
          event.preventDefault();
          save.run(new FormData(event.currentTarget));
        }}
      >
        <FormError message={save.error} />
        <Field label="Name">{(props) => <Input {...props} name="name" defaultValue={entity.name} required maxLength={120} />}</Field>
        <Field label="Kind">
          {(props) => (
            <Select {...props} name="kind" defaultValue={entity.kind}>
              {(Object.keys(ENTITY_KINDS) as EntityKind[]).map((kind) => (
                <option key={kind} value={kind}>
                  {ENTITY_KINDS[kind].name}
                </option>
              ))}
            </Select>
          )}
        </Field>
        <div className="flex justify-end">
          <Button type="submit" variant="primary" busy={save.busy}>
            Save
          </Button>
        </div>
      </form>
      <div className="mt-6 border-t pt-5">
        <h3 className="font-medium">Join with another entity</h3>
        <p className="mb-3 mt-1 text-muted">When two names mean the same thing. Archive remembers it for documents that you add later. This cannot be undone.</p>
        <FormError message={join.error} />
        <Input aria-label="Find the other entity" placeholder="Find the other entity" value={text} onChange={(e) => setText(e.target.value)} maxLength={100} />
        <ul className="mt-2 max-h-52 overflow-y-auto">
          {text.trim() &&
            found?.map((other) => (
              <li key={other.id} className="flex items-center gap-2 py-1">
                <EntityMark kind={other.kind} />
                <span className="min-w-0 flex-1 truncate">{other.name}</span>
                <Button size="sm" busy={join.busy} onClick={() => join.run(other)}>
                  Join
                </Button>
              </li>
            ))}
        </ul>
      </div>
    </Dialog>
  );
}
