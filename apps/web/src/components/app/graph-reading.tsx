"use client";

import { useState } from "react";
import { toast } from "sonner";
import { api, refresh, useApi } from "@/lib/api";
import type { GraphStatus, LanguageModel } from "@/lib/types";
import { formatNumber, plural } from "@/lib/utils";
import { useWorkspace } from "@/lib/workspace";
import { KindIcon } from "../micro/kind-icon";
import { Button } from "../ui/button";
import { Dialog } from "../ui/dialog";
import { Check, FormError } from "../ui/field";
import { useAction } from "../ui/use-action";

type Read = GraphStatus["documents"][number];

function state({ done, waiting, failed }: Read) {
  if (waiting) return `${done} of ${done + waiting + failed} passages`;
  if (failed) return `${failed} failed`;
  return done ? "Read" : "Not read";
}

export function ReadingProgress({ status }: { status: GraphStatus }) {
  const { api: path, canEdit } = useWorkspace();
  const waiting = status.documents.reduce((sum, d) => sum + d.waiting, 0);
  const done = status.documents.reduce((sum, d) => sum + (d.waiting ? d.done : 0), 0);
  const failed = status.documents.filter((d) => d.failed > 0);
  const stop = useAction(() => api.post(`${path}/graph/stop`).then(() => refresh(`${path}/graph`)));
  const again = useAction(() => api.post(`${path}/graph/build`, { documents: failed.map((d) => d.id) }).then(() => refresh(`${path}/graph`)));

  if (waiting > 0) {
    const minutes = status.average_ms && Math.ceil((waiting * status.average_ms) / 60_000);
    return (
      <div className="mb-5 flex flex-wrap items-center gap-x-4 gap-y-2 border bg-panel px-4 py-3">
        <p role="status" className="min-w-0 flex-1">
          Reading, {plural(waiting, "passage")} to go{minutes ? `, about ${plural(minutes, "minute")}` : ""}
        </p>
        <progress value={done} max={done + waiting} aria-label="Passages read" className="h-1.5 w-40 appearance-none bg-raised [&::-moz-progress-bar]:bg-sky [&::-webkit-progress-bar]:bg-raised [&::-webkit-progress-value]:bg-sky" />
        {canEdit && (
          <Button size="sm" busy={stop.busy} onClick={() => stop.run()}>
            Stop
          </Button>
        )}
        <FormError message={stop.error} />
      </div>
    );
  }
  if (failed.length === 0) return null;
  return (
    <div role="alert" className="mb-5 flex flex-wrap items-center gap-x-4 gap-y-2 border border-critical/60 px-4 py-3">
      <p className="min-w-0 flex-1">
        {plural(failed.reduce((sum, d) => sum + d.failed, 0), "passage")} could not be read. {failed[0].error}
      </p>
      {canEdit && (
        <Button size="sm" busy={again.busy} onClick={() => again.run()}>
          Try again
        </Button>
      )}
      <FormError message={again.error} />
    </div>
  );
}

export function ReadDocuments({ open, onOpenChange, status }: { open: boolean; onOpenChange: (open: boolean) => void; status?: GraphStatus }) {
  const { api: path, isOwner } = useWorkspace();
  const model = useApi<LanguageModel>(open ? `${path}/model` : null).data;
  const [left, setLeft] = useState<string[]>([]);
  const documents = status?.documents ?? [];
  const unread = documents.filter((d) => d.done + d.waiting === 0 || d.failed > 0);
  const chosen = unread.filter((d) => !left.includes(d.id));

  const build = useAction(async () => {
    const { passages } = await api.post<{ passages: number }>(`${path}/graph/build`, { documents: chosen.map((d) => d.id) });
    await refresh(`${path}/graph`);
    onOpenChange(false);
    toast.success(`${plural(passages, "passage")} to read.`);
  });
  const automatic = useAction(async (value: boolean) => {
    await api.put(`${path}/graph/settings`, { automatic: value });
    await refresh(`${path}/graph/status`);
  });

  return (
    <Dialog open={open} onOpenChange={onOpenChange} title="Read documents for the graph" description="The model is asked once for each passage, so a long document takes a while. You can keep working.">
      <FormError message={build.error || automatic.error} />
      {model && !model.provider && <p className="mb-4 border-l-2 border-apricot pl-3">No language model is set up. The installation guide explains how to add one.</p>}
      {documents.length === 0 && <p className="text-muted">This workspace has no indexed documents yet.</p>}
      <ul className="max-h-64 divide-y overflow-y-auto border-y empty:hidden">
        {documents.map((document) => {
          const waiting = unread.includes(document);
          return (
            <li key={document.id}>
              <label className="flex items-center gap-3 py-2">
                <input
                  type="checkbox"
                  className="accent-lavender"
                  disabled={!waiting}
                  checked={!waiting || !left.includes(document.id)}
                  onChange={(e) => setLeft(e.target.checked ? left.filter((id) => id !== document.id) : [...left, document.id])}
                />
                <KindIcon kind={document.kind} className="size-4" />
                <span className="min-w-0 flex-1 truncate">{document.title}</span>
                <span className="shrink-0 text-[11px] text-muted">{state(document)}</span>
              </label>
            </li>
          );
        })}
      </ul>
      {isOwner && status && (
        <div className="mt-4">
          <Check label="Read every new document too" checked={status.automatic} disabled={automatic.busy} onChange={(e) => automatic.run(e.target.checked)} />
        </div>
      )}
      <div className="mt-5 flex flex-wrap items-center justify-end gap-3">
        {model?.name && <span className="mr-auto text-[11px] text-muted">{model.name}</span>}
        <Button variant="primary" busy={build.busy} disabled={chosen.length === 0 || !model?.provider} onClick={() => build.run()}>
          Read {chosen.length > 0 ? `${formatNumber(chosen.length)} ${chosen.length === 1 ? "document" : "documents"}` : "documents"}
        </Button>
      </div>
    </Dialog>
  );
}
