"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { toast } from "sonner";
import { api, refresh, useApi } from "@/lib/api";
import type { Document } from "@/lib/types";
import { useWorkspace } from "@/lib/workspace";
import { Button } from "../ui/button";
import { ConfirmDialog } from "../ui/dialog";
import { FormError } from "../ui/field";
import { Failure, Loading } from "../ui/panel";
import { useAction } from "../ui/use-action";
import { StatusText } from "./status";

type Note = Document & { content: string };

export function NoteEditor() {
  const { document: id } = useParams<{ document: string }>();
  const { api: path } = useWorkspace();
  const isNew = id === "new";
  const note = useApi<Note>(isNew ? null : `${path}/notes/${id}`);
  if (note.error) return <Failure message={note.error.message} />;
  if (!isNew && !note.data) return <Loading />;
  return <Editor key={id} note={note.data} />;
}

function Editor({ note }: { note?: Note }) {
  const { api: path, page, canEdit } = useWorkspace();
  const router = useRouter();
  const [title, setTitle] = useState(note?.title ?? "");
  const [content, setContent] = useState(note?.content ?? "");
  const [removing, setRemoving] = useState(false);
  const changed = title !== (note?.title ?? "") || content !== (note?.content ?? "");
  const save = useAction(async () => {
    const saved = note ? await api.put<Note>(`${path}/notes/${note.id}`, { title, content }) : await api.post<Note>(`${path}/notes`, { title, content });
    await refresh(path);
    toast("Note saved");
    if (!note) router.replace(`${page}/notes/${saved.id}`);
  });

  useEffect(() => {
    if (!changed) return;
    const warn = (event: BeforeUnloadEvent) => event.preventDefault();
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [changed]);

  return (
    <form
      className="mx-auto max-w-3xl"
      onSubmit={(event) => {
        event.preventDefault();
        void save.run();
      }}
    >
      <div className="mb-8 flex flex-wrap items-center justify-between gap-3 text-xs text-muted">
        <Link href={`${page}/notes`} className="hover:text-ink">
          ← Notes
        </Link>
        <div className="flex items-center gap-3">
          {note?.latest && <StatusText status={note.latest.status} />}
          {note && (
            <Button asChild size="sm">
              <Link href={`${page}/documents/${note.id}`}>Read</Link>
            </Button>
          )}
          {note && canEdit && (
            <Button size="sm" variant="quiet" onClick={() => setRemoving(true)}>
              Delete
            </Button>
          )}
          {canEdit && (
            <Button type="submit" size="sm" variant="primary" busy={save.busy} disabled={!changed || !title.trim() || !content.trim()}>
              Save
            </Button>
          )}
        </div>
      </div>
      <FormError message={save.error} />
      <input
        aria-label="Title"
        placeholder="Title"
        required
        maxLength={300}
        readOnly={!canEdit}
        value={title}
        onChange={(e) => setTitle(e.target.value)}
        className="reading w-full bg-transparent text-4xl font-medium leading-tight placeholder:text-muted focus:outline-none"
      />
      <textarea
        aria-label="Text"
        placeholder="Write in Markdown"
        required
        maxLength={200_000}
        readOnly={!canEdit}
        value={content}
        onChange={(e) => setContent(e.target.value)}
        className="reading mt-6 min-h-[60dvh] w-full resize-none bg-transparent [field-sizing:content] placeholder:text-muted focus:outline-none"
      />
      {note && (
        <ConfirmDialog
          open={removing}
          onOpenChange={setRemoving}
          title="Delete this note?"
          description="All of its versions are deleted too."
          action="Delete note"
          onConfirm={async () => {
            await api.delete(`${path}/documents/${note.id}`);
            router.replace(`${page}/notes`);
            await refresh(path);
          }}
        />
      )}
    </form>
  );
}
