"use client";

import { useParams } from "next/navigation";
import { useApi } from "./api";
import type { Workspace } from "./types";

/** The workspace in the address, with the paths of its API and pages. */
export function useWorkspace() {
  const { workspace: id } = useParams<{ workspace: string }>();
  const { data, error, mutate } = useApi<Workspace>(id ? `/workspaces/${id}` : null);
  return {
    id,
    workspace: data,
    error,
    refresh: mutate,
    api: `/workspaces/${id}`,
    page: `/w/${id}`,
    canEdit: data ? data.role !== "viewer" : false,
    isOwner: data?.role === "owner",
  };
}
