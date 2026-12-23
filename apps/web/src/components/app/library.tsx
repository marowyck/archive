"use client";

import Link from "next/link";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useEffect, useState } from "react";
import { toast } from "sonner";
import { api, query, refresh, useApi } from "@/lib/api";
import { flatten, isWorking, KIND_NAMES, summary } from "@/lib/documents";
import type { Collection, Document, Facets, Kind, Page } from "@/lib/types";
import { formatDate, plural } from "@/lib/utils";
import { useWorkspace } from "@/lib/workspace";
import { KindIcon } from "../micro/kind-icon";
import { Button } from "../ui/button";
import { Input, Select } from "../ui/field";
import { Empty, Failure, Loading, PageHeader } from "../ui/panel";
import { Table, Td, Th } from "../ui/table";
import { AddDocuments } from "./add-documents";
import { StatusText } from "./status";

const FILTERS = ["q", "kind", "tag", "category", "collection", "status", "sort"] as const;
const PAGE = 50;

/** Filters live in the address, so a filtered library can be shared and survives going back. */
function useFilters() {
  const params = useSearchParams();
  const router = useRouter();
  const pathname = usePathname();
  const values = Object.fromEntries(FILTERS.map((name) => [name, params.get(name) ?? ""])) as Record<(typeof FILTERS)[number], string>;
  const offset = Number(params.get("offset")) || 0;
  function set(changes: Record<string, string | number>) {
    router.replace(pathname + query({ ...values, ...changes }), { scroll: false });
  }
  return { values, offset, set };
}

export function Library() {
  const { api: path, page, canEdit } = useWorkspace();
  const { values, offset, set } = useFilters();
  const [adding, setAdding] = useState(false);
  const [selected, setSelected] = useState<string[]>([]);
  const list = useApi<Page<Document>>(`${path}/documents${query({ ...values, offset, limit: PAGE })}`, {
    keepPreviousData: true,
    refreshInterval: (data) => (data?.items.some((d) => isWorking(d.latest?.status)) ? 2000 : 0),
  });
  const filtered = FILTERS.some((name) => name !== "sort" && values[name]);

  return (
    <>
      <PageHeader title="Library" description={list.data && plural(list.data.total, "document")}>
        {canEdit && (
          <Button variant="primary" onClick={() => setAdding(true)}>
            Add documents
          </Button>
        )}
      </PageHeader>
      <Filters values={values} set={set} />
      {selected.length > 0 && <Selection ids={selected} collection={values.collection} onDone={() => setSelected([])} />}
      {list.error && <Failure message={list.error.message} onRetry={() => list.mutate()} />}
      {!list.data && !list.error && <Loading />}
      {list.data?.items.length === 0 &&
        (filtered ? (
          <Empty title="Nothing matches these filters">
            <Button onClick={() => set(Object.fromEntries(FILTERS.map((name) => [name, ""])))}>Clear filters</Button>
          </Empty>
        ) : (
          <Empty title="This library is empty">
            <p>Add PDFs, office files, web pages or images. Each one is read, split into passages and made searchable.</p>
          </Empty>
        ))}
      {list.data && list.data.items.length > 0 && (
        <div className="rounded-md border bg-panel">
          <Table label="Documents">
            <thead>
              <tr>
                {canEdit && <Th className="w-8 pr-0" />}
                <Th>Title</Th>
                <Th>Status</Th>
                <Th>Updated</Th>
              </tr>
            </thead>
            <tbody>
              {list.data.items.map((document) => (
                <tr key={document.id} className="hover:bg-raised/50">
                  {canEdit && (
                    <Td className="pr-0 align-middle">
                      <input
                        type="checkbox"
                        aria-label={`Select ${document.title}`}
                        className="size-3.5 accent-lavender"
                        checked={selected.includes(document.id)}
                        onChange={(e) => setSelected(e.target.checked ? [...selected, document.id] : selected.filter((id) => id !== document.id))}
                      />
                    </Td>
                  )}
                  <Td className="min-w-48 sm:min-w-72">
                    <div className="flex items-center gap-3">
                      <KindIcon kind={document.kind} className="h-9 w-8" />
                      <div className="min-w-0">
                        <Link href={`${page}/documents/${document.id}`} className="text-[0.8125rem] underline-offset-4 hover:underline">
                          {document.title}
                        </Link>
                        <p className="text-[11px] text-muted">
                          {[document.author, document.latest && summary(document.latest, document.kind)].filter(Boolean).join(" · ")}
                          {document.tags.map((tag) => (
                            <button key={tag} type="button" onClick={() => set({ tag })} className="ml-2 text-lavender hover:underline">
                              #{tag}
                            </button>
                          ))}
                        </p>
                      </div>
                    </div>
                  </Td>
                  <Td className="align-middle">{document.latest && <StatusText status={document.latest.status} />}</Td>
                  <Td className="whitespace-nowrap align-middle text-muted">{formatDate(document.updated_at)}</Td>
                </tr>
              ))}
            </tbody>
          </Table>
          {list.data.total > PAGE && (
            <div className="flex items-center justify-between border-t px-4 py-2 text-xs text-muted">
              <span className="figures">
                {offset + 1} to {Math.min(offset + PAGE, list.data.total)} of {list.data.total}
              </span>
              <span className="flex gap-2">
                <Button size="sm" disabled={offset === 0} onClick={() => set({ offset: Math.max(0, offset - PAGE) })}>
                  Previous
                </Button>
                <Button size="sm" disabled={offset + PAGE >= list.data.total} onClick={() => set({ offset: offset + PAGE })}>
                  Next
                </Button>
              </span>
            </div>
          )}
        </div>
      )}
      <AddDocuments key={values.collection} open={adding} onOpenChange={setAdding} collection={values.collection} />
    </>
  );
}

function Filters({ values, set }: Pick<ReturnType<typeof useFilters>, "values" | "set">) {
  const { api: path } = useWorkspace();
  const facets = useApi<Facets>(`${path}/facets`);
  const collections = useApi<Collection[]>(`${path}/collections`);
  const [text, setText] = useState(values.q);

  useEffect(() => {
    if (text === values.q) return;
    const timer = setTimeout(() => set({ q: text }), 250);
    return () => clearTimeout(timer);
  });

  const select = (name: "kind" | "tag" | "category", all: string, options?: { value: string }[], text?: (value: string) => string) =>
    options && options.length > 0 ? (
      <Select aria-label={all} value={values[name]} onChange={(e) => set({ [name]: e.target.value })} className="w-auto max-w-44">
        <option value="">{all}</option>
        {options.map(({ value }) => (
          <option key={value} value={value}>
            {text ? text(value) : value}
          </option>
        ))}
      </Select>
    ) : null;

  return (
    <div className="mb-4 flex flex-wrap gap-2">
      <Input type="search" aria-label="Find by title or author" placeholder="Title or author" value={text} onChange={(e) => setText(e.target.value)} className="w-full sm:w-64" />
      {select("kind", "All formats", facets.data?.kinds, (value) => KIND_NAMES[value as Kind])}
      {collections.data && collections.data.length > 0 && (
        <Select aria-label="All collections" value={values.collection} onChange={(e) => set({ collection: e.target.value })} className="w-auto max-w-52">
          <option value="">All collections</option>
          {flatten(collections.data).map((c) => (
            <option key={c.id} value={c.id}>
              {"\u2003".repeat(c.depth) + c.name}
            </option>
          ))}
        </Select>
      )}
      {select("tag", "All tags", facets.data?.tags)}
      {select("category", "All categories", facets.data?.categories)}
      <Select aria-label="Status" value={values.status} onChange={(e) => set({ status: e.target.value })} className="w-auto">
        <option value="">Any status</option>
        <option value="ready">Indexed</option>
        <option value="working">In progress</option>
        <option value="failed">Failed</option>
      </Select>
      <Select aria-label="Order" value={values.sort} onChange={(e) => set({ sort: e.target.value })} className="w-auto">
        <option value="">Newest first</option>
        <option value="title">By title</option>
        <option value="published">By publication date</option>
      </Select>
    </div>
  );
}

function Selection({ ids, collection, onDone }: { ids: string[]; collection: string; onDone: () => void }) {
  const { api: path, page } = useWorkspace();
  const { data } = useApi<Collection[]>(`${path}/collections`);

  async function change(target: string, suffix: string, message: string) {
    try {
      await api.post(`${path}/collections/${target}/documents${suffix}`, { ids });
      await refresh(path);
      toast(message);
      onDone();
    } catch (problem) {
      toast.error((problem as Error).message);
    }
  }

  return (
    <div className="mb-3 flex flex-wrap items-center gap-3 border border-lavender px-4 py-2 text-xs">
      <span>{plural(ids.length, "document")} selected</span>
      {data?.length ? (
        <Select aria-label="Add to collection" value="" onChange={(e) => change(e.target.value, "", "Added to the collection")} className="w-52">
          <option value="" disabled>
            Add to collection
          </option>
          {flatten(data).map((c) => (
            <option key={c.id} value={c.id}>
              {"\u2003".repeat(c.depth) + c.name}
            </option>
          ))}
        </Select>
      ) : (
        <Link href={`${page}/collections`} className="underline underline-offset-4">
          Create a collection first
        </Link>
      )}
      {collection && (
        <Button size="sm" onClick={() => change(collection, "/remove", "Removed from the collection")}>
          Remove from this collection
        </Button>
      )}
      <Button size="sm" variant="quiet" onClick={onDone}>
        Clear
      </Button>
    </div>
  );
}
