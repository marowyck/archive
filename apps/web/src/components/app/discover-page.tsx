"use client";

import Link from "next/link";
import { useState } from "react";
import { toast } from "sonner";
import { api, query, refresh, useApi } from "@/lib/api";
import type { Contradictions, LanguageModel, Recurring, Topics } from "@/lib/types";
import { formatNumber, plural } from "@/lib/utils";
import { useWorkspace } from "@/lib/workspace";
import { EntityMark } from "../micro/entity-mark";
import { Button } from "../ui/button";
import { Failure, Loading, PageHeader, Panel } from "../ui/panel";
import { useAction } from "../ui/use-action";
import { Quote } from "./quote";

export function DiscoverPage() {
  return (
    <>
      <PageHeader title="Discover" description="What your documents have in common, and where they disagree. Every finding shows its passages." />
      <div className="grid grid-cols-1 items-start gap-6 xl:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
        <div className="min-w-0 space-y-6">
          <Subjects />
          <Disagreements />
        </div>
        <Repeated />
      </div>
    </>
  );
}

function Subjects() {
  const { api: path } = useWorkspace();
  const { data, error } = useApi<Topics>(`${path}/topics`);
  const [open, setOpen] = useState(0);
  const most = Math.max(1, ...(data?.topics.map((t) => t.passages) ?? []));
  return (
    <Panel title="Subjects" aside={data && data.topics.length > 0 && plural(data.read, "passage")} flush>
      {error && <Failure message={error.message} />}
      {!data && !error && <Loading />}
      {data && data.topics.length === 0 && <p className="p-4 text-muted">Archive groups passages by meaning when there are enough of them. Add more documents to see their subjects.</p>}
      <ul className="divide-y">
        {data?.topics.map((topic, i) => (
          <li key={topic.words.join()}>
            <button type="button" aria-expanded={open === i} onClick={() => setOpen(open === i ? -1 : i)} className="block w-full px-4 py-3 text-left hover:bg-raised">
              <span className="flex flex-wrap items-baseline justify-between gap-x-4">
                <span className="display text-xl">{topic.words.slice(0, 4).join(", ")}</span>
                <span className="text-[11px] text-muted">
                  {plural(topic.passages, "passage")} in {plural(topic.documents, "document")}
                </span>
              </span>
              <span aria-hidden className="mt-2 block h-1 bg-raised">
                <span className="block h-full bg-lavender" style={{ width: `${(topic.passages / most) * 100}%` }} />
              </span>
            </button>
            {open === i && (
              <div className="space-y-4 px-4 pb-5 pt-1">
                {topic.examples.map((item) => (
                  <Quote key={item.version_id + item.start} item={item} long />
                ))}
              </div>
            )}
          </li>
        ))}
      </ul>
      {data && data.read < data.passages && (
        <p className="border-t px-4 py-3 text-[11px] text-muted">
          Read {formatNumber(data.read)} evenly spaced passages of {formatNumber(data.passages)}.
        </p>
      )}
    </Panel>
  );
}

function Repeated() {
  const { api: path, page } = useWorkspace();
  const { data, error } = useApi<Recurring[]>(`${path}/recurring`);
  return (
    <Panel title="Named in several documents" flush>
      {error && <Failure message={error.message} />}
      {!data && !error && <Loading />}
      {data?.length === 0 && (
        <p className="p-4 text-muted">
          Nothing yet. This list comes from the{" "}
          <Link href={`${page}/graph`} className="text-ink underline underline-offset-4">
            graph
          </Link>
          , so documents must be read for it first.
        </p>
      )}
      <ul className="divide-y">
        {data?.map((entity) => (
          <li key={entity.id}>
            <Link href={`${page}/graph${query({ entity: entity.id })}`} className="flex items-center gap-3 px-4 py-2.5 hover:bg-raised">
              <EntityMark kind={entity.kind} className="size-3 shrink-0" />
              <span className="min-w-0 flex-1 break-words">{entity.name}</span>
              <span className="shrink-0 text-[11px] text-muted">{plural(entity.documents, "document")}</span>
            </Link>
          </li>
        ))}
      </ul>
    </Panel>
  );
}

function Disagreements() {
  const { api: path, canEdit } = useWorkspace();
  const model = useApi<LanguageModel>(`${path}/model`).data;
  const { data, error } = useApi<Contradictions>(`${path}/contradictions`, { refreshInterval: (d) => (d?.waiting ? 3000 : 0) });
  const look = useAction(async () => {
    const { pairs } = await api.post<{ pairs: number }>(`${path}/contradictions`);
    if (pairs === 0) toast("Every pair of similar passages was already compared");
    await refresh(`${path}/contradictions`);
  });
  const dismiss = useAction(async (id: string) => {
    await api.post(`${path}/contradictions/${id}/dismiss`);
    await refresh(`${path}/contradictions`);
  });
  const total = data ? data.waiting + data.done + data.failed : 0;
  const problem = look.error ?? dismiss.error ?? (data?.failed ? `${plural(data.failed, "comparison")} failed. ${data.error}` : undefined);
  return (
    <Panel
      title="Possible contradictions"
      aside={
        canEdit &&
        model?.provider && (
          <Button size="sm" busy={look.busy || Boolean(data?.waiting)} onClick={() => look.run()}>
            Compare passages
          </Button>
        )
      }
    >
      {error && <Failure message={error.message} />}
      {!data && !error && <Loading rows={3} />}
      {problem && (
        <p role="alert" className="mb-4 border-l-2 border-critical pl-3">
          {problem}
        </p>
      )}
      {data && data.waiting > 0 && (
        <p role="status" className="mb-4 text-muted">
          Comparing: {total - data.waiting} of {plural(total, "pair")} read
        </p>
      )}
      {data && data.items.length === 0 && data.waiting === 0 && (
        <p className="text-muted">
          {model && !model.provider
            ? "This needs a language model, and none is set up."
            : data.done > 0
              ? `None found in ${plural(data.done, "pair")} of similar passages.`
              : "A language model compares the most similar passages of different documents. Archive shows a contradiction only when both quotations are in the text."}
        </p>
      )}
      <ul className="space-y-6">
        {data?.items.map((item) => (
          <li key={item.id} className="border-b pb-6 last:border-0 last:pb-0">
            <div className="grid gap-4 sm:grid-cols-2">
              {item.sides.map((side) => (
                <Quote key={side.version_id} item={side} long />
              ))}
            </div>
            <div className="mt-3 flex flex-wrap items-center justify-between gap-3">
              <p className="min-w-0 flex-1 basis-64 text-xs text-muted">
                {item.explanation} <span className="whitespace-nowrap">Judged by {item.model}.</span>
              </p>
              {canEdit && (
                <Button size="sm" variant="quiet" onClick={() => dismiss.run(item.id)}>
                  Dismiss
                </Button>
              )}
            </div>
          </li>
        ))}
      </ul>
    </Panel>
  );
}
