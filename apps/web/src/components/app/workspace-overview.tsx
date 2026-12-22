"use client";

import Link from "next/link";
import { useWorkspace } from "@/lib/workspace";
import { WorkspaceMark } from "../micro/marks";
import { Button } from "../ui/button";
import { Failure, Loading } from "../ui/panel";

export function WorkspaceOverview() {
  const { workspace, error, page, isOwner } = useWorkspace();
  if (error) return <Failure message={error.message} />;
  if (!workspace) return <Loading />;
  return (
    <div className="flex flex-wrap items-center gap-6">
      <WorkspaceMark mark={workspace.mark} color={workspace.color} className="size-20" />
      <div className="min-w-0 flex-1">
        <h1 className="display break-words text-4xl sm:text-[3.1rem]">{workspace.name}</h1>
        {workspace.description && <p className="mt-2 max-w-2xl text-muted">{workspace.description}</p>}
      </div>
      {isOwner && (
        <Button asChild>
          <Link href={`${page}/settings`}>Settings</Link>
        </Button>
      )}
    </div>
  );
}
