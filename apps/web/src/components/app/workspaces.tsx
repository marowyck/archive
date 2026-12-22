"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { api, refresh, useApi } from "@/lib/api";
import type { Workspace } from "@/lib/types";
import { label } from "@/lib/utils";
import { WorkspaceMark } from "../micro/marks";
import { Button } from "../ui/button";
import { Dialog } from "../ui/dialog";
import { Empty, Failure, Loading, PageHeader } from "../ui/panel";
import { WorkspaceForm, type WorkspaceFields } from "./workspace-form";

export function Workspaces() {
  const router = useRouter();
  const { data, error, mutate } = useApi<Workspace[]>("/workspaces");
  const [adding, setAdding] = useState(false);

  async function create(fields: WorkspaceFields) {
    const workspace = await api.post<Workspace>("/workspaces", fields);
    await refresh("/workspaces");
    router.push(`/w/${workspace.id}`);
  }

  return (
    <>
      <PageHeader title="Workspaces" description="Each one has its own documents, people and settings. Nothing crosses between them.">
        <Button variant="primary" onClick={() => setAdding(true)}>
          New workspace
        </Button>
      </PageHeader>
      {error && <Failure message={error.message} onRetry={() => mutate()} />}
      {!data && !error && <Loading />}
      {data?.length === 0 && (
        <Empty title="No workspaces yet">
          <p>Create one for a course, a project or a subject you follow.</p>
        </Empty>
      )}
      <ul className="grid gap-px border bg-line empty:hidden sm:grid-cols-2 xl:grid-cols-3">
        {data?.map((workspace) => (
          <li key={workspace.id} className="bg-ground">
            <Link href={`/w/${workspace.id}`} className="flex h-full min-h-44 flex-col p-5 hover:bg-panel">
              <div className="flex items-start justify-between">
                <WorkspaceMark mark={workspace.mark} color={workspace.color} className="size-12" />
                <span className="text-xs text-muted">{label(workspace.role)}</span>
              </div>
              <h2 className="dot mt-auto pt-6 text-2xl leading-tight">{workspace.name}</h2>
              <p className="mt-1 line-clamp-2 text-muted">{workspace.description}</p>
            </Link>
          </li>
        ))}
      </ul>
      <Dialog open={adding} onOpenChange={setAdding} title="New workspace">
        <WorkspaceForm action="Create workspace" onSave={create} />
      </Dialog>
    </>
  );
}
