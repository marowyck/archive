"use client";

import { FolderPlus, Pencil, Trash2 } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { api, refresh, useApi } from "@/lib/api";
import { flatten, type TreeNode } from "@/lib/documents";
import type { Collection } from "@/lib/types";
import { plural } from "@/lib/utils";
import { useWorkspace } from "@/lib/workspace";
import { Button } from "../ui/button";
import { ConfirmDialog, Dialog } from "../ui/dialog";
import { Field, FormError, Input, Select, Textarea } from "../ui/field";
import { Empty, Failure, Loading, PageHeader } from "../ui/panel";
import { useAction } from "../ui/use-action";

type Editing = { collection?: TreeNode; parent?: string };

export function Collections() {
  const { api: path, page, canEdit } = useWorkspace();
  const { data, error, mutate } = useApi<Collection[]>(`${path}/collections`);
  const [editing, setEditing] = useState<Editing | null>(null);
  const [removing, setRemoving] = useState<TreeNode | null>(null);
  const tree = flatten(data ?? []);

  return (
    <>
      <PageHeader title="Collections" description="Group documents by subject. A document can be in several, and collections can hold others.">
        {canEdit && (
          <Button variant="primary" onClick={() => setEditing({})}>
            New collection
          </Button>
        )}
      </PageHeader>
      {error && <Failure message={error.message} onRetry={() => mutate()} />}
      {!data && !error && <Loading />}
      {data?.length === 0 && (
        <Empty title="No collections yet">
          <p>Use them to keep a course, a theme or a chapter together, and to ask questions about only those documents.</p>
        </Empty>
      )}
      <ul className="border-t empty:hidden">
        {tree.map((node) => (
          <li key={node.id} className="flex items-center gap-4 border-b py-3" style={{ paddingLeft: `${node.depth * 1.75}rem` }}>
            {node.depth > 0 && <span aria-hidden className="-mr-2 h-4 w-3 -translate-y-1.5 border-b border-l border-edge" />}
            <div className="min-w-0 flex-1">
              <Link href={`${page}/library?collection=${node.id}`} className="underline-offset-4 hover:underline">
                {node.name}
              </Link>
              {node.description && <p className="truncate text-xs text-muted">{node.description}</p>}
            </div>
            <span className="figures whitespace-nowrap text-xs text-muted">{plural(node.documents, "document")}</span>
            {canEdit && (
              <span className="flex">
                <Button variant="quiet" size="icon" aria-label={`Add a collection inside ${node.name}`} title="Add inside" onClick={() => setEditing({ parent: node.id })}>
                  <FolderPlus />
                </Button>
                <Button variant="quiet" size="icon" aria-label={`Edit ${node.name}`} title="Edit" onClick={() => setEditing({ collection: node })}>
                  <Pencil />
                </Button>
                <Button variant="quiet" size="icon" aria-label={`Delete ${node.name}`} title="Delete" onClick={() => setRemoving(node)}>
                  <Trash2 />
                </Button>
              </span>
            )}
          </li>
        ))}
      </ul>
      {editing && <CollectionDialog editing={editing} tree={tree} onClose={() => setEditing(null)} />}
      {removing && (
        <ConfirmDialog
          open
          onOpenChange={() => setRemoving(null)}
          title={`Delete ${removing.name}?`}
          description="Collections inside it are deleted too. The documents stay in the library."
          action="Delete collection"
          onConfirm={async () => {
            await api.delete(`${path}/collections/${removing.id}`);
            await refresh(path);
          }}
        />
      )}
    </>
  );
}

function CollectionDialog({ editing, tree, onClose }: { editing: Editing; tree: TreeNode[]; onClose: () => void }) {
  const { api: path } = useWorkspace();
  const { collection } = editing;
  const save = useAction(async (form: FormData) => {
    const body = { name: form.get("name"), description: form.get("description"), parent_id: form.get("parent") || null };
    if (collection) await api.patch(`${path}/collections/${collection.id}`, body);
    else await api.post(`${path}/collections`, body);
    await refresh(path);
    onClose();
  });
  return (
    <Dialog open onOpenChange={onClose} title={collection ? "Edit collection" : "New collection"}>
      <form
        className="space-y-5"
        onSubmit={(event) => {
          event.preventDefault();
          void save.run(new FormData(event.currentTarget));
        }}
      >
        <FormError message={save.error} />
        <Field label="Name">{(props) => <Input name="name" required maxLength={100} defaultValue={collection?.name} {...props} />}</Field>
        <Field label="Description">{(props) => <Textarea name="description" maxLength={500} defaultValue={collection?.description} {...props} />}</Field>
        <Field label="Inside">
          {(props) => (
            <Select name="parent" defaultValue={collection?.parent_id ?? editing.parent ?? ""} {...props}>
              <option value="">Top level</option>
              {tree
                .filter((c) => c.id !== collection?.id)
                .map((c) => (
                  <option key={c.id} value={c.id}>
                    {"\u2003".repeat(c.depth) + c.name}
                  </option>
                ))}
            </Select>
          )}
        </Field>
        <Button type="submit" variant="primary" busy={save.busy}>
          {collection ? "Save" : "Create collection"}
        </Button>
      </form>
    </Dialog>
  );
}
