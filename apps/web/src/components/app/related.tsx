"use client";

import Link from "next/link";
import { useState } from "react";
import { useApi } from "@/lib/api";
import type { EntityRef, Related as Data } from "@/lib/types";
import { plural } from "@/lib/utils";
import { useWorkspace } from "@/lib/workspace";
import { KindIcon } from "../micro/kind-icon";
import { Button } from "../ui/button";
import { Dialog } from "../ui/dialog";
import { Loading, Panel } from "../ui/panel";
import { Quote } from "./quote";

/** Other documents that say similar things, or that name the same people and places. */
export function Related({ id }: { id: string }) {
  const { api: path, page } = useWorkspace();
  const { data, error } = useApi<Data>(`${path}/documents/${id}/related`);
  const [shown, setShown] = useState<Data["similar"][number]>();
  return (
    <Panel title="Related documents">
      {error && <p role="alert">{error.message}</p>}
      {!data && !error && <Loading rows={3} />}
      {data && data.similar.length + data.complements.length === 0 && <p className="text-xs text-muted">No other document says something close to this one.</p>}
      <ul className="space-y-4 text-xs">
        {data?.similar.map((item) => (
          <li key={item.id}>
            <Title item={item} page={page} />
            <Button size="sm" variant="quiet" className="-ml-2" onClick={() => setShown(item)}>
              See {plural(item.passages, "similar passage")}
            </Button>
          </li>
        ))}
        {data?.complements.map((item) => (
          <li key={item.id}>
            <Title item={item} page={page} />
            <p className="mt-1 text-muted">Says other things about {names(item.entities)}.</p>
          </li>
        ))}
      </ul>
      <Dialog open={Boolean(shown)} onOpenChange={() => setShown(undefined)} title={`Similar to ${shown?.title ?? ""}`} wide>
        <ul className="space-y-6">
          {shown?.pairs.map((pair) => (
            <li key={pair.here.start} className="grid gap-4 sm:grid-cols-2">
              <Quote item={pair.here} long />
              <Quote item={pair.there} long />
            </li>
          ))}
        </ul>
        {shown && shown.entities.length > 0 && <p className="mt-6 border-t pt-4 text-xs text-muted">Both name {names(shown.entities)}.</p>}
      </Dialog>
    </Panel>
  );
}

const names = (entities: EntityRef[]) => new Intl.ListFormat("en").format(entities.map((e) => e.name));

function Title({ item, page }: { item: { id: string; title: string; kind: Data["similar"][number]["kind"] }; page: string }) {
  return (
    <Link href={`${page}/documents/${item.id}`} className="flex items-start gap-2 hover:underline">
      <KindIcon kind={item.kind} className="mt-0.5 size-4 shrink-0" />
      <span className="min-w-0 break-words">{item.title}</span>
    </Link>
  );
}
