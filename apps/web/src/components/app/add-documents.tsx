"use client";

import { Upload } from "lucide-react";
import Link from "next/link";
import { useRef, useState } from "react";
import { type ApiError, api, refresh, useApi } from "@/lib/api";
import { ACCEPT, flatten } from "@/lib/documents";
import type { Collection } from "@/lib/types";
import { cn } from "@/lib/utils";
import { useWorkspace } from "@/lib/workspace";
import { Button } from "../ui/button";
import { Dialog } from "../ui/dialog";
import { Field, FormError, Input, Select } from "../ui/field";
import { useAction } from "../ui/use-action";

interface Transfer {
  name: string;
  state: "sending" | "added" | "failed";
  message?: string;
  existing?: string;
}

const AT_ONCE = 3;

/** Files, from the button or dropped, and web pages by address. */
export function AddDocuments({ open, onOpenChange, collection }: { open: boolean; onOpenChange: (open: boolean) => void; collection?: string }) {
  const { api: path, page } = useWorkspace();
  const collections = useApi<Collection[]>(open ? `${path}/collections` : null);
  const input = useRef<HTMLInputElement>(null);
  const [target, setTarget] = useState(collection ?? "");
  const [over, setOver] = useState(false);
  const [transfers, setTransfers] = useState<Transfer[]>([]);
  const sending = transfers.some((t) => t.state === "sending");

  const update = (index: number, change: Partial<Transfer>) => setTransfers((all) => all.map((t, i) => (i === index ? { ...t, ...change } : t)));

  async function send(files: File[]) {
    const first = transfers.length;
    setTransfers((all) => [...all, ...files.map((f): Transfer => ({ name: f.name, state: "sending" }))]);
    const waiting = files.map((file, i) => ({ file, index: first + i }));
    async function worker() {
      for (let next = waiting.shift(); next; next = waiting.shift()) {
        const { file, index } = next;
        const body = new FormData();
        body.append("file", file);
        if (target) body.append("collection_id", target);
        try {
          await api.post(`${path}/documents/upload`, body);
          update(index, { state: "added" });
        } catch (problem) {
          const { message, detail } = problem as ApiError;
          update(index, { state: "failed", message, existing: detail?.document_id });
        }
      }
    }
    await Promise.all(Array.from({ length: AT_ONCE }, worker));
    await refresh(path);
  }

  const addPage = useAction(async (form: HTMLFormElement) => {
    await api.post(`${path}/documents/web`, { url: new FormData(form).get("url"), collection_id: target || null });
    form.reset();
    await refresh(path);
    onOpenChange(false);
  });

  return (
    <Dialog
      open={open}
      onOpenChange={(value) => {
        onOpenChange(value);
        if (!value && !sending) setTransfers([]);
      }}
      title="Add documents"
      wide
    >
      <div className="space-y-6">
        {collections.data && collections.data.length > 0 && (
          <Field label="Collection">
            {(props) => (
              <Select value={target} onChange={(e) => setTarget(e.target.value)} {...props}>
                <option value="">None</option>
                {flatten(collections.data ?? []).map((c) => (
                  <option key={c.id} value={c.id}>
                    {"\u2003".repeat(c.depth) + c.name}
                  </option>
                ))}
              </Select>
            )}
          </Field>
        )}
        <div
          onDragOver={(e) => {
            e.preventDefault();
            setOver(true);
          }}
          onDragLeave={() => setOver(false)}
          onDrop={(e) => {
            e.preventDefault();
            setOver(false);
            void send([...e.dataTransfer.files]);
          }}
          className={cn("flex flex-col items-center gap-3 rounded-md border border-dashed border-edge px-6 py-9 text-center", over && "border-lavender bg-raised")}
        >
          <Upload className="size-5 text-lavender" aria-hidden />
          <p>Drop files here, or choose them.</p>
          <Button onClick={() => input.current?.click()}>Choose files</Button>
          <p className="text-[11px] text-muted">PDF, Word, PowerPoint, Excel, CSV, text, Markdown, HTML and images, up to 100 MB each</p>
          <input
            ref={input}
            type="file"
            multiple
            accept={ACCEPT}
            aria-label="Files"
            className="sr-only"
            tabIndex={-1}
            onChange={(e) => {
              void send([...(e.target.files ?? [])]);
              e.target.value = "";
            }}
          />
        </div>
        {transfers.length > 0 && (
          <ul aria-live="polite" className="max-h-52 divide-y overflow-y-auto border-y text-xs">
            {transfers.map((t, i) => (
              <li key={i} className="flex items-start justify-between gap-4 py-2">
                <span className="min-w-0 truncate">{t.name}</span>
                <span className={cn("max-w-[60%] text-right", t.state === "failed" ? "text-critical" : t.state === "added" ? "text-mint" : "pulse-line text-muted")}>
                  {t.state === "sending" ? "Sending" : t.state === "added" ? "Added" : t.message}
                  {t.existing && (
                    <Link href={`${page}/documents/${t.existing}`} className="ml-2 text-ink underline underline-offset-4">
                      Open it
                    </Link>
                  )}
                </span>
              </li>
            ))}
          </ul>
        )}
        <form
          className="border-t pt-5"
          onSubmit={(event) => {
            event.preventDefault();
            void addPage.run(event.currentTarget);
          }}
        >
          <FormError message={addPage.error} />
          <Field label="Or add a web page">
            {(props) => (
              <div className="flex gap-2">
                <Input name="url" required placeholder="https://" maxLength={2000} {...props} />
                <Button type="submit" busy={addPage.busy}>
                  Add page
                </Button>
              </div>
            )}
          </Field>
        </form>
      </div>
    </Dialog>
  );
}
