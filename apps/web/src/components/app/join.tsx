"use client";

import { useRouter } from "next/navigation";
import { useSyncExternalStore } from "react";
import { api, refresh } from "@/lib/api";
import type { Workspace } from "@/lib/types";
import { Button } from "../ui/button";
import { FormError } from "../ui/field";
import { PageHeader } from "../ui/panel";
import { useAction } from "../ui/use-action";

const KEY = "archive-invitation";

/** The token is after the #, which signing in would lose, so it waits in this tab. */
function readToken() {
  const token = location.hash.slice(1);
  if (token) sessionStorage.setItem(KEY, token);
  return sessionStorage.getItem(KEY) ?? "";
}

export function Join() {
  const router = useRouter();
  const token = useSyncExternalStore(() => () => undefined, readToken, () => "");
  const accept = useAction(async () => {
    const workspace = await api.post<Workspace>(`/invitations/${encodeURIComponent(token)}/accept`);
    sessionStorage.removeItem(KEY);
    await refresh("/workspaces");
    router.replace(`/w/${workspace.id}`);
  });

  return (
    <div className="mx-auto max-w-md py-16">
      <PageHeader title="Join a workspace" description="Someone shared a workspace with you." />
      <FormError message={token ? accept.error : "This link has no invitation in it. Ask for a new one."} />
      <Button variant="primary" busy={accept.busy} disabled={!token} onClick={() => accept.run()}>
        Join
      </Button>
    </div>
  );
}
