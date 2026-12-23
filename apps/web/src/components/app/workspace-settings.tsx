"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { toast } from "sonner";
import { api, refresh, useApi, useUser } from "@/lib/api";
import type { Invitation, Member, Role } from "@/lib/types";
import { formatDate, label } from "@/lib/utils";
import { useWorkspace } from "@/lib/workspace";
import { Button } from "../ui/button";
import { ConfirmDialog } from "../ui/dialog";
import { FormError, Input, Select } from "../ui/field";
import { Failure, Loading, PageHeader, Panel } from "../ui/panel";
import { Table, Td, Th } from "../ui/table";
import { useAction } from "../ui/use-action";
import { IndexSettings } from "./index-settings";
import { WorkspaceForm, type WorkspaceFields } from "./workspace-form";

export function WorkspaceSettings() {
  const { workspace, error, api: path, isOwner } = useWorkspace();
  const router = useRouter();
  const [removing, setRemoving] = useState(false);
  if (error) return <Failure message={error.message} />;
  if (!workspace) return <Loading />;

  async function save(fields: WorkspaceFields) {
    await api.patch(path, fields);
    await refresh("/workspaces");
    toast("Workspace saved");
  }

  async function remove() {
    await api.delete(path);
    router.replace("/workspaces");
    await refresh("/workspaces");
  }

  return (
    <>
      <PageHeader title="Settings" description={workspace.name} />
      <div className="grid grid-cols-1 gap-6 xl:grid-cols-[1fr_1.3fr]">
        {isOwner && (
          <Panel title="Identity">
            <WorkspaceForm initial={workspace} action="Save" onSave={save} />
          </Panel>
        )}
        <div className="space-y-6">
          {isOwner && <IndexSettings />}
          <Members />
          {isOwner && <Invitations />}
          {isOwner && (
            <Panel title="Delete workspace">
              <p className="mb-4 text-muted">Removes the workspace and everything in it, for everyone. This cannot be undone.</p>
              <Button variant="danger" onClick={() => setRemoving(true)}>
                Delete workspace
              </Button>
            </Panel>
          )}
        </div>
      </div>
      <ConfirmDialog
        open={removing}
        onOpenChange={setRemoving}
        title={`Delete ${workspace.name}?`}
        description="Every document, note and conversation in it will be gone, for all members."
        action="Delete workspace"
        onConfirm={remove}
      />
    </>
  );
}

function Members() {
  const { api: path, isOwner } = useWorkspace();
  const router = useRouter();
  const me = useUser().data;
  const members = useApi<Member[]>(`${path}/members`);
  const [leaving, setLeaving] = useState<Member | null>(null);
  const change = useAction(async (member: Member, role: string) => {
    await api.patch(`${path}/members/${member.user_id}`, { role });
    await refresh(path);
  });

  async function remove(member: Member) {
    await api.delete(`${path}/members/${member.user_id}`);
    if (member.user_id === me?.id) router.replace("/workspaces");
    await refresh("/workspaces");
  }

  return (
    <Panel title="Members" flush>
      <div className="px-4 pt-4 empty:hidden">
        <FormError message={change.error} />
      </div>
      <Table label="Members">
        <thead>
          <tr>
            <Th>Name</Th>
            <Th>Role</Th>
            <Th />
          </tr>
        </thead>
        <tbody>
          {members.data?.map((member) => (
            <tr key={member.user_id}>
              <Td>
                {member.name}
                <br />
                <span className="text-muted">{member.email}</span>
              </Td>
              <Td>
                {isOwner ? (
                  <Select aria-label={`Role of ${member.name}`} value={member.role} disabled={change.busy} onChange={(e) => change.run(member, e.target.value)} className="w-28">
                    {(["viewer", "editor", "owner"] satisfies Role[]).map((role) => (
                      <option key={role} value={role}>
                        {label(role)}
                      </option>
                    ))}
                  </Select>
                ) : (
                  label(member.role)
                )}
              </Td>
              <Td right>
                {(isOwner || member.user_id === me?.id) && (
                  <Button size="sm" variant="quiet" onClick={() => setLeaving(member)}>
                    {member.user_id === me?.id ? "Leave" : "Remove"}
                  </Button>
                )}
              </Td>
            </tr>
          ))}
        </tbody>
      </Table>
      {leaving && (
        <ConfirmDialog
          open
          onOpenChange={() => setLeaving(null)}
          title={leaving.user_id === me?.id ? "Leave this workspace?" : `Remove ${leaving.name}?`}
          description="Access ends now. A new invitation is needed to come back."
          action={leaving.user_id === me?.id ? "Leave" : "Remove"}
          onConfirm={() => remove(leaving)}
        />
      )}
    </Panel>
  );
}

function Invitations() {
  const { api: path } = useWorkspace();
  const invitations = useApi<Invitation[]>(`${path}/invitations`);
  const [role, setRole] = useState("viewer");
  const [link, setLink] = useState("");
  const create = useAction(async () => {
    const created = await api.post<{ url: string }>(`${path}/invitations`, { role });
    setLink(created.url);
    await refresh(`${path}/invitations`);
  });
  const revoke = useAction(async (id: string) => {
    await api.delete(`${path}/invitations/${id}`);
    setLink("");
    await refresh(`${path}/invitations`);
  });

  return (
    <Panel title="Invite someone">
      <FormError message={create.error || revoke.error} />
      <div className="flex gap-2">
        <Select aria-label="Role for the new member" value={role} onChange={(e) => setRole(e.target.value)} className="w-64">
          <option value="viewer">Viewer: read and ask</option>
          <option value="editor">Editor: add and change</option>
        </Select>
        <Button variant="primary" busy={create.busy} onClick={() => create.run()}>
          Create link
        </Button>
      </div>
      {link && (
        <div className="mt-4">
          <div className="flex gap-2">
            <Input readOnly value={link} aria-label="Invitation link" onFocus={(e) => e.target.select()} />
            <Button onClick={() => navigator.clipboard.writeText(link).then(() => toast("Link copied"), () => toast("Copy the link from the field"))}>Copy</Button>
          </div>
          <p className="mt-2 text-[11px] text-muted">Works once. It is not shown again, so copy it now.</p>
        </div>
      )}
      {invitations.data && invitations.data.length > 0 && (
        <ul className="mt-5 divide-y border-t">
          {invitations.data.map((invitation) => (
            <li key={invitation.id} className="flex items-center justify-between gap-3 py-2 text-xs">
              <span>
                {label(invitation.role)} link, expires {formatDate(invitation.expires_at)}
              </span>
              <Button size="sm" variant="quiet" busy={revoke.busy} onClick={() => revoke.run(invitation.id)}>
                Revoke
              </Button>
            </li>
          ))}
        </ul>
      )}
    </Panel>
  );
}
