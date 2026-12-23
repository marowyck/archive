"use client";

import Link from "next/link";
import { useApi } from "@/lib/api";
import type { Document, Page } from "@/lib/types";
import { formatDate, plural } from "@/lib/utils";
import { useWorkspace } from "@/lib/workspace";
import { Button } from "../ui/button";
import { Empty, Failure, Loading, PageHeader } from "../ui/panel";

export function Notes() {
  const { api: path, page, canEdit } = useWorkspace();
  const { data, error, mutate } = useApi<Page<Document>>(`${path}/documents?source=note&limit=100`);
  return (
    <>
      <PageHeader title="Notes" description="Your own writing, searchable with everything else.">
        {canEdit && (
          <Button asChild variant="primary">
            <Link href={`${page}/notes/new`}>New note</Link>
          </Button>
        )}
      </PageHeader>
      {error && <Failure message={error.message} onRetry={() => mutate()} />}
      {!data && !error && <Loading />}
      {data?.items.length === 0 && (
        <Empty title="No notes yet">
          <p>Write in Markdown. Each time you save, the earlier text is kept as a version.</p>
        </Empty>
      )}
      <ul className="grid gap-px border bg-line empty:hidden sm:grid-cols-2 xl:grid-cols-3">
        {data?.items.map((note) => (
          <li key={note.id} className="bg-ground">
            <Link href={`${page}/notes/${note.id}`} className="flex h-full min-h-32 flex-col p-5 hover:bg-panel">
              <h2 className="reading text-xl leading-snug">{note.title}</h2>
              <p className="mt-auto pt-6 text-[11px] text-muted">
                {formatDate(note.updated_at)}
                {note.latest && `, ${plural(note.latest.words, "word")}`}
              </p>
            </Link>
          </li>
        ))}
      </ul>
    </>
  );
}
