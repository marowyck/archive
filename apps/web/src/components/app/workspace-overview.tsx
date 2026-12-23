"use client";

import { Search } from "lucide-react";
import Link from "next/link";
import { useApi } from "@/lib/api";
import { isWorking, summary } from "@/lib/documents";
import type { Document, IndexStatus, Page } from "@/lib/types";
import { formatDate, formatNumber } from "@/lib/utils";
import { useWorkspace } from "@/lib/workspace";
import { KindIcon } from "../micro/kind-icon";
import { WorkspaceMark } from "../micro/marks";
import { Button } from "../ui/button";
import { Empty, Failure, Loading, Stat, StatRow } from "../ui/panel";
import { StatusText } from "./status";

export function WorkspaceOverview() {
  const { workspace, error, page, api: path, canEdit, isOwner } = useWorkspace();
  const recent = useApi<Page<Document>>(`${path}/documents?limit=6`, { refreshInterval: (data) => (data?.items.some((d) => isWorking(d.latest?.status)) ? 2000 : 0) });
  const index = useApi<IndexStatus>(`${path}/index`);
  if (error) return <Failure message={error.message} />;
  if (!workspace) return <Loading />;
  return (
    <>
      <div className="flex flex-wrap items-center gap-6">
        <WorkspaceMark mark={workspace.mark} color={workspace.color} className="size-20" />
        <div className="min-w-0 flex-1 basis-52">
          <h1 className="display break-words text-[2rem] sm:text-[3.1rem]">{workspace.name}</h1>
          {workspace.description && <p className="mt-2 max-w-2xl text-muted">{workspace.description}</p>}
        </div>
        {isOwner && (
          <Button asChild>
            <Link href={`${page}/settings`}>Settings</Link>
          </Button>
        )}
      </div>
      {recent.data?.total === 0 && (
        <Empty title="Start with a document">
          <p>Everything here is found through what you add: papers, books, web pages, slides, spreadsheets and your own notes.</p>
          {canEdit && (
            <Button asChild variant="primary">
              <Link href={`${page}/library`}>Go to the library</Link>
            </Button>
          )}
        </Empty>
      )}
      {recent.data && recent.data.total > 0 && (
        <div className="mt-10 space-y-10">
          <form action={`${page}/search`} role="search" className="flex items-center gap-3 border-b-2 border-edge pb-2 focus-within:border-lavender">
            <Search aria-hidden className="size-5 shrink-0 text-muted" />
            <input name="q" type="search" required maxLength={1000} aria-label="Search the workspace" placeholder="What are you looking for?" className="reading min-w-0 flex-1 bg-transparent text-xl placeholder:text-muted focus:outline-none sm:text-2xl" />
            <Button type="submit">Search</Button>
          </form>
          <StatRow className="sm:grid-cols-3">
            <Stat label="Documents" value={formatNumber(recent.data.total)} />
            <Stat label="Passages" value={formatNumber(index.data?.passages)} note={index.data && `${formatNumber(index.data.average_tokens)} tokens on average`} />
            <Stat label="Dimensions of each vector" value={formatNumber(index.data?.model?.dimensions)} note={index.data?.model?.name} />
          </StatRow>
          <section>
            <h2 className="tag mb-3">Added recently</h2>
            <ul className="border-t">
              {recent.data.items.map((document) => (
                <li key={document.id} className="border-b">
                  <Link href={`${page}/documents/${document.id}`} className="flex items-center gap-4 py-3 hover:bg-panel">
                    <KindIcon kind={document.kind} className="h-8 w-7" />
                    <span className="min-w-0 flex-1">
                      <span className="block truncate">{document.title}</span>
                      <span className="text-[11px] text-muted">{document.latest && summary(document.latest, document.kind)}</span>
                    </span>
                    <span className="hidden text-xs text-muted sm:block">{formatDate(document.updated_at)}</span>
                    <span className="text-xs">{document.latest && <StatusText status={document.latest.status} />}</span>
                  </Link>
                </li>
              ))}
            </ul>
          </section>
        </div>
      )}
    </>
  );
}
