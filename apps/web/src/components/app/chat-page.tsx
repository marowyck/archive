"use client";

import { ArrowUp, Plus, Square } from "lucide-react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { toast } from "sonner";
import { api, follow, refresh, useApi } from "@/lib/api";
import { flatten } from "@/lib/documents";
import type { Answer, Collection, Conversation, DetailedConversation, Document, LanguageModel, Page, Scope } from "@/lib/types";
import { cn, plural } from "@/lib/utils";
import { useWorkspace } from "@/lib/workspace";
import { Button } from "../ui/button";
import { ConfirmDialog, Dialog } from "../ui/dialog";
import { Field, FormError, Input } from "../ui/field";
import { Empty, Failure, Loading, PageHeader } from "../ui/panel";
import { useAction } from "../ui/use-action";
import { AnswerView, type Progress } from "./answer";

interface Live extends Progress {
  answer: Answer;
}

export function ChatPage() {
  const { api: path, page } = useWorkspace();
  const params = useSearchParams();
  const router = useRouter();
  const id = params.get("c");
  const document = params.get("document");
  const model = useApi<LanguageModel>(`${path}/model`);
  const conversations = useApi<Conversation[]>(`${path}/conversations`);
  const [live, setLive] = useState<Live>();
  const following = live?.answer.conversation_id === id;
  const current = useApi<DetailedConversation>(id ? `${path}/conversations/${id}` : null, {
    // When the page was closed and opened again, the answer is still being written on the server.
    refreshInterval: (data) => (!following && data?.answers.at(-1)?.status === "working" ? 1000 : 0),
  });
  const [draftScope, setDraftScope] = useState<Scope>(document ? { documents: [document] } : {});
  const scope = id ? (current.data?.filters ?? {}) : draftScope;

  async function write(url: string, body?: unknown) {
    try {
      await follow(url, body, (name, data) => {
        if (name === "start") setLive({ answer: data as Answer, step: "", draft: "" });
        if (name === "step") setLive((was) => was && { ...was, step: (data as { name: string }).name });
        if (name === "draft") setLive((was) => was && { ...was, draft: (data as { text: string }).text });
        if (name === "done") setLive((was) => was && { ...was, answer: data as Answer });
      });
    } finally {
      await refresh(`${path}/conversations`);
      setLive(undefined);
    }
  }

  async function ask(question: string) {
    let conversation = id;
    if (!conversation) {
      const created = await api.post<Conversation>(`${path}/conversations`, { filters: draftScope });
      conversation = created.id;
      router.replace(`${page}/chat?c=${conversation}`, { scroll: false });
    }
    await write(`${path}/conversations/${conversation}/ask`, { question });
  }

  async function again(answer: Answer) {
    setLive({ answer: { ...answer, status: "working" }, step: "", draft: "" });
    await write(`${path}/answers/${answer.id}/again`).catch((problem: Error) => toast(problem.message));
  }

  async function changeScope(filters: Scope) {
    if (!id) return setDraftScope(filters);
    await api.patch(`${path}/conversations/${id}`, { filters });
    await current.mutate();
  }

  const saved = current.data?.answers ?? [];
  // The live answer replaces its saved copy, and also the one that it is written again from.
  const answers = following && live ? [...saved.filter((a) => a.id !== live.answer.id && a.created_at < live.answer.created_at), live.answer] : saved;
  const working = answers.at(-1)?.status === "working" ? answers.at(-1) : undefined;

  if (model.data?.provider === null) {
    return (
      <>
        <PageHeader title="Chat" />
        <Empty title="No language model is set up">
          <p>Archive can answer with a model on your own computer, through Ollama, or with Claude. Set ARCHIVE_AI_PROVIDER in the .env file and start Archive again. Search works without it.</p>
        </Empty>
      </>
    );
  }

  return (
    <div className="grid grid-cols-1 gap-10 xl:grid-cols-[14rem_minmax(0,1fr)]">
      <History conversations={conversations.data} current={id} />
      <section aria-label="Conversation" className="min-w-0">
        {id && current.data ? <Title key={id} conversation={current.data} /> : <PageHeader title="Ask your documents" description="Every sentence comes with the words that support it. What cannot be proved is not shown as a fact." />}
        {current.error && <Failure message={current.error.message} />}
        {id && current.isLoading && !following && <Loading />}
        <div aria-live="polite" aria-busy={working !== undefined}>
          {answers.map((answer, i) => (
            <AnswerView
              key={answer.id}
              answer={answer}
              progress={following && live?.answer.id === answer.id ? live : undefined}
              last={i === answers.length - 1}
              onAgain={() => again(answer)}
              onChange={() => current.mutate()}
            />
          ))}
        </div>
        {!current.error && <Composer onAsk={ask} working={working} scope={scope} onScope={changeScope} model={model.data?.name} />}
      </section>
    </div>
  );
}

function History({ conversations, current }: { conversations?: Conversation[]; current: string | null }) {
  const { page } = useWorkspace();
  return (
    <nav aria-label="Conversations" className="order-last min-w-0 xl:order-none">
      <Button asChild className="mb-4 w-full">
        <Link href={`${page}/chat`}>
          <Plus /> New conversation
        </Link>
      </Button>
      {conversations && conversations.length > 0 && (
        <ul className="max-h-[70dvh] overflow-y-auto border-t text-xs">
          {conversations.map((c) => (
            <li key={c.id} className="border-b">
              <Link href={`${page}/chat?c=${c.id}`} aria-current={c.id === current ? "page" : undefined} className={cn("block px-2 py-2.5", c.id === current ? "bg-raised" : "text-muted hover:text-ink")}>
                <span className="line-clamp-2 break-words">{c.title}</span>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </nav>
  );
}

function Title({ conversation }: { conversation: DetailedConversation }) {
  const { api: path, page } = useWorkspace();
  const router = useRouter();
  const [open, setOpen] = useState<"rename" | "delete">();
  const url = `${path}/conversations/${conversation.id}`;
  const rename = useAction(async (title: string) => {
    await api.patch(url, { title });
    await refresh(`${path}/conversations`);
    setOpen(undefined);
  });
  return (
    <div className="mb-8 flex flex-wrap items-center justify-between gap-3 border-b pb-3">
      <h1 className="min-w-0 flex-1 basis-60 break-words text-xs text-muted">{conversation.title}</h1>
      <div className="flex">
        <Button size="sm" variant="quiet" onClick={() => setOpen("rename")}>
          Rename
        </Button>
        <Button size="sm" variant="quiet" asChild>
          <a href={`/api/v1${url}/export`} download>
            Export
          </a>
        </Button>
        <Button size="sm" variant="quiet" onClick={() => setOpen("delete")}>
          Delete
        </Button>
      </div>
      <Dialog open={open === "rename"} onOpenChange={() => setOpen(undefined)} title="Rename conversation">
        <form
          onSubmit={(event) => {
            event.preventDefault();
            void rename.run(String(new FormData(event.currentTarget).get("title")));
          }}
        >
          <FormError message={rename.error} />
          <Field label="Title">
            {(props) => <Input {...props} name="title" required maxLength={200} defaultValue={conversation.title} />}
          </Field>
          <div className="mt-4 flex justify-end">
            <Button type="submit" variant="primary" busy={rename.busy}>
              Save
            </Button>
          </div>
        </form>
      </Dialog>
      <ConfirmDialog
        open={open === "delete"}
        onOpenChange={() => setOpen(undefined)}
        title="Delete this conversation?"
        description="Its questions and answers are removed. The documents stay."
        action="Delete conversation"
        onConfirm={async () => {
          await api.delete(url);
          router.replace(`${page}/chat`);
          await refresh(`${path}/conversations`);
        }}
      />
    </div>
  );
}

function Composer({ onAsk, working, scope, onScope, model }: { onAsk: (question: string) => Promise<void>; working?: Answer; scope: Scope; onScope: (scope: Scope) => Promise<void>; model?: string | null }) {
  const { api: path } = useWorkspace();
  const [text, setText] = useState("");
  const [choosing, setChoosing] = useState(false);
  const input = useRef<HTMLTextAreaElement>(null);
  const { run, busy, error } = useAction(async (question: string) => {
    setText("");
    try {
      await onAsk(question);
    } catch (problem) {
      setText(question);
      throw problem;
    }
  });
  const waiting = busy || working !== undefined;
  const chosen = (scope.documents?.length ?? 0) + (scope.collections?.length ?? 0);

  useEffect(() => input.current?.focus({ preventScroll: true }), []);

  return (
    <form
      onSubmit={(event) => {
        event.preventDefault();
        if (text.trim() && !waiting) void run(text.trim());
      }}
      className="mt-4"
    >
      <FormError message={error} />
      <div className="rounded-md border border-edge bg-panel focus-within:border-lavender">
        <textarea
          ref={input}
          aria-label="Question"
          placeholder="What do you want to know?"
          rows={2}
          maxLength={2000}
          value={text}
          onChange={(event) => setText(event.target.value)}
          onKeyDown={(event) => {
            if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) {
              event.preventDefault();
              event.currentTarget.form?.requestSubmit();
            }
          }}
          className="reading block w-full resize-none bg-transparent px-4 pt-3 text-lg placeholder:text-muted focus:outline-none"
        />
        <div className="flex items-center justify-between gap-3 p-2">
          <Button size="sm" variant="quiet" onClick={() => setChoosing(true)}>
            {chosen === 0 ? "All documents" : `Only ${plural(chosen, "source")}`}
          </Button>
          <div className="flex min-w-0 items-center gap-3">
            {model && <span className="truncate text-[11px] text-muted">{model}</span>}
            {working ? (
              <Button size="icon" aria-label="Stop" title="Stop" onClick={() => api.post(`${path}/answers/${working.id}/stop`).catch((problem: Error) => toast(problem.message))}>
                <Square />
              </Button>
            ) : (
              <Button type="submit" size="icon" variant="primary" aria-label="Ask" title="Ask" disabled={!text.trim() || waiting}>
                <ArrowUp />
              </Button>
            )}
          </div>
        </div>
      </div>
      {choosing && <ScopeDialog scope={scope} onClose={() => setChoosing(false)} onSave={onScope} />}
    </form>
  );
}

function ScopeDialog({ scope, onClose, onSave }: { scope: Scope; onClose: () => void; onSave: (scope: Scope) => Promise<void> }) {
  const { api: path } = useWorkspace();
  const collections = useApi<Collection[]>(`${path}/collections`).data;
  const documents = useApi<Page<Document>>(`${path}/documents?limit=100`).data;
  const [chosen, setChosen] = useState(new Set([...(scope.documents ?? []), ...(scope.collections ?? [])]));
  const save = useAction(async () => {
    await onSave({
      documents: documents?.items.filter((d) => chosen.has(d.id)).map((d) => d.id) ?? [],
      collections: collections?.filter((c) => chosen.has(c.id)).map((c) => c.id) ?? [],
    });
    onClose();
  });
  const toggle = (id: string) => {
    const next = new Set(chosen);
    if (!next.delete(id)) next.add(id);
    setChosen(next);
  };
  const option = (id: string, text: string, depth = 0) => (
    <label key={id} className="flex cursor-pointer items-center gap-3 py-1.5" style={{ paddingLeft: `${depth}rem` }}>
      <input type="checkbox" checked={chosen.has(id)} onChange={() => toggle(id)} className="size-4 accent-lavender" />
      <span className="min-w-0 break-words">{text}</span>
    </label>
  );
  return (
    <Dialog open onOpenChange={onClose} title="What can the answer use?" description="Choose nothing to use every document." wide>
      <FormError message={save.error} />
      {(!collections || !documents) && <Loading rows={3} />}
      <div className="max-h-[50dvh] space-y-5 overflow-y-auto">
        {collections && collections.length > 0 && (
          <fieldset>
            <legend className="tag mb-1">Collections</legend>
            {flatten(collections).map((c) => option(c.id, c.name, c.depth))}
          </fieldset>
        )}
        {documents && (
          <fieldset>
            <legend className="tag mb-1">Documents</legend>
            {documents.items.map((d) => option(d.id, d.title))}
          </fieldset>
        )}
      </div>
      <div className="mt-5 flex justify-end gap-2">
        <Button variant="quiet" onClick={() => setChosen(new Set())}>
          Use everything
        </Button>
        <Button variant="primary" busy={save.busy} disabled={!documents || !collections} onClick={() => save.run()}>
          Save
        </Button>
      </div>
    </Dialog>
  );
}
