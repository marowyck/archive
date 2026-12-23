"use client";

import { usePathname, useSearchParams } from "next/navigation";
import { useDeferredValue, useRef, useState } from "react";
import { api, query, refresh, useApi } from "@/lib/api";
import type { Dataset, DetailedDataset } from "@/lib/types";
import { plural } from "@/lib/utils";
import { useWorkspace } from "@/lib/workspace";
import { Button } from "../ui/button";
import { ConfirmDialog, Dialog } from "../ui/dialog";
import { Field, FormError, Input, Select, Textarea } from "../ui/field";
import { Empty, Failure, Loading, PageHeader, Panel } from "../ui/panel";
import { useAction } from "../ui/use-action";
import { Evaluations } from "./evaluations";
import { NewEvaluation } from "./new-evaluation";

interface Listed {
  total: number;
  items: { id: string; title: string }[];
}

/** Questions with known answers, and how well each configuration finds them. */
export function QualityPage() {
  const { api: path, canEdit } = useWorkspace();
  const params = useSearchParams();
  const pathname = usePathname();
  const [dialog, setDialog] = useState<"set" | "question" | "run" | "delete">();
  const sets = useApi<Dataset[]>(`${path}/datasets`);
  const chosen = sets.data?.find((d) => d.id === params.get("set")) ?? sets.data?.[0];
  const set = useApi<DetailedDataset>(chosen ? `${path}/datasets/${chosen.id}` : null, {
    refreshInterval: (d) => (d?.evaluations.some((e) => e.status === "waiting" || e.status === "running") ? 2000 : 0),
  });
  const go = (id: string) => window.history.replaceState(null, "", pathname + query({ set: id }));
  const close = () => setDialog(undefined);
  const failure = sets.error ?? set.error;
  return (
    <>
      <PageHeader title="Quality" description="Ask questions whose answers you know, and compare how well each configuration does.">
        {canEdit && <Button onClick={() => setDialog("set")}>New question set</Button>}
        {canEdit && set.data && set.data.cases.length > 0 && (
          <Button variant="primary" onClick={() => setDialog("run")}>
            Run evaluation
          </Button>
        )}
      </PageHeader>
      {failure && <Failure message={failure.message} onRetry={() => (sets.mutate(), set.mutate())} />}
      {!sets.data && !sets.error && <Loading />}
      {sets.data?.length === 0 && (
        <Empty title="No question set yet">
          <p>Write a few questions, and the words of your documents that answer each one. Archive then measures whether searches find those words, and whether answers quote them.</p>
        </Empty>
      )}
      {sets.data && sets.data.length > 1 && (
        <Select aria-label="Question set" value={chosen?.id} onChange={(e) => go(e.target.value)} className="mb-5 w-auto max-w-full">
          {sets.data.map((d) => (
            <option key={d.id} value={d.id}>
              {d.name}
            </option>
          ))}
        </Select>
      )}
      {chosen && !set.data && !set.error && <Loading />}
      {set.data && (
        <div className="space-y-6">
          <Evaluations key={set.data.id} evaluations={set.data.evaluations} />
          <Questions data={set.data} onAdd={() => setDialog("question")} onDelete={() => setDialog("delete")} />
        </div>
      )}
      {dialog === "set" && <NewSet onClose={close} onCreated={go} />}
      {dialog === "question" && set.data && <NewQuestion set={set.data.id} onClose={close} />}
      {dialog === "run" && set.data && <NewEvaluation set={set.data.id} onClose={close} />}
      <ConfirmDialog
        open={dialog === "delete"}
        onOpenChange={close}
        title="Delete this question set?"
        description="Its questions and every evaluation made with them are deleted for everyone in the workspace."
        action="Delete question set"
        onConfirm={async () => {
          await api.delete(`${path}/datasets/${chosen?.id}`);
          await refresh(`${path}/datasets`);
        }}
      />
    </>
  );
}

function Questions({ data, onAdd, onDelete }: { data: DetailedDataset; onAdd: () => void; onDelete: () => void }) {
  const { api: path, canEdit } = useWorkspace();
  const remove = useAction(async (id: string) => {
    await api.delete(`${path}/datasets/${data.id}/cases/${id}`);
    await refresh(`${path}/datasets`);
  });
  return (
    <Panel
      title={data.name}
      aside={
        <span className="flex flex-wrap items-center gap-2">
          {plural(data.cases.length, "question")}
          {canEdit && (
            <>
              <Button size="sm" onClick={onAdd}>
                Add question
              </Button>
              <Button size="sm" variant="quiet" onClick={onDelete}>
                Delete set
              </Button>
            </>
          )}
        </span>
      }
      flush
    >
      <FormError message={remove.error} />
      {data.description && <p className="border-b px-4 py-3 text-muted">{data.description}</p>}
      {data.cases.length === 0 && <p className="p-4 text-muted">Add the first question to run an evaluation.</p>}
      <ol className="divide-y">
        {data.cases.map((item, i) => (
          <li key={item.id} className="grid grid-cols-[2rem_minmax(0,1fr)_auto] gap-3 px-4 py-3">
            <span className="dot text-xl leading-6 text-muted">{i + 1}</span>
            <div className="min-w-0 space-y-1.5">
              <p>{item.question}</p>
              {item.answer && <p className="text-xs text-muted">{item.answer}</p>}
              {item.evidence.map((e) => (
                <p key={e.quote} className="reading border-l-2 border-apricot pl-3 text-[15px] leading-snug">
                  {e.quote}
                  <span className="block font-mono text-[11px] text-muted">{e.title ?? "The document was deleted"}</span>
                </p>
              ))}
              {item.evidence.length === 0 && <p className="text-xs text-muted">Not in the documents. The right result is to refuse to answer.</p>}
            </div>
            {canEdit && (
              <Button size="sm" variant="quiet" aria-label={`Delete question ${i + 1}`} onClick={() => remove.run(item.id)}>
                Delete
              </Button>
            )}
          </li>
        ))}
      </ol>
    </Panel>
  );
}

function NewSet({ onClose, onCreated }: { onClose: () => void; onCreated: (id: string) => void }) {
  const { api: path } = useWorkspace();
  const file = useRef<HTMLInputElement>(null);
  const save = useAction(async (name: string) => {
    let body: Record<string, unknown> = { name };
    const chosen = file.current?.files?.[0];
    if (chosen) {
      try {
        body = { ...JSON.parse(await chosen.text()), name };
      } catch {
        throw new Error("This file is not valid JSON.");
      }
    }
    const { id } = await api.post<{ id: string }>(`${path}/datasets`, body);
    await refresh(`${path}/datasets`);
    onCreated(id);
    onClose();
  });
  return (
    <Dialog open onOpenChange={onClose} title="New question set">
      <form
        className="space-y-4"
        onSubmit={(event) => {
          event.preventDefault();
          void save.run(String(new FormData(event.currentTarget).get("name")));
        }}
      >
        <FormError message={save.error} />
        <Field label="Name">{(props) => <Input name="name" required maxLength={100} {...props} />}</Field>
        <Field label="Questions from a file (optional)" hint="JSON with a list of cases. Each has a question, an answer, and evidence with the title of a document and a quotation.">
          {(props) => <Input ref={file} type="file" accept=".json,application/json" className="h-auto py-1.5" {...props} />}
        </Field>
        <Button type="submit" variant="primary" busy={save.busy}>
          Create question set
        </Button>
      </form>
    </Dialog>
  );
}

function NewQuestion({ set, onClose }: { set: string; onClose: () => void }) {
  const { api: path } = useWorkspace();
  const [wanted, setWanted] = useState("");
  const documents = useApi<Listed>(`${path}/documents${query({ limit: 100, q: useDeferredValue(wanted.trim()) })}`, { keepPreviousData: true }).data;
  const [many, setMany] = useState(false);
  if (documents && documents.total > 100 && !many) setMany(true);
  const [document, setDocument] = useState("");
  const save = useAction(async (form: FormData) => {
    const evidence = document ? [{ document_id: document, quote: String(form.get("quote")) }] : [];
    await api.post(`${path}/datasets/${set}/cases`, { question: String(form.get("question")), answer: String(form.get("answer")), evidence });
    await refresh(`${path}/datasets`);
    onClose();
  });
  return (
    <Dialog open onOpenChange={onClose} title="Add question" wide>
      <form
        className="space-y-4"
        onSubmit={(event) => {
          event.preventDefault();
          void save.run(new FormData(event.currentTarget));
        }}
      >
        <FormError message={save.error} />
        <Field label="Question">{(props) => <Input name="question" required maxLength={1000} {...props} />}</Field>
        <Field label="Expected answer (optional)">{(props) => <Input name="answer" maxLength={2000} {...props} />}</Field>
        {many && <Field label="Find a document">{(props) => <Input type="search" value={wanted} onChange={(e) => (setWanted(e.target.value), setDocument(""))} {...props} />}</Field>}
        <Field label="Document with the answer">
          {(props) => (
            <Select value={document} onChange={(e) => setDocument(e.target.value)} {...props}>
              <option value="">None, the documents do not answer it</option>
              {documents?.items.map((d) => (
                <option key={d.id} value={d.id}>
                  {d.title}
                </option>
              ))}
            </Select>
          )}
        </Field>
        {document && (
          <Field label="Words that answer it" hint="Copy them exactly as they are in the document.">
            {(props) => <Textarea name="quote" required minLength={4} maxLength={1000} {...props} />}
          </Field>
        )}
        <Button type="submit" variant="primary" busy={save.busy}>
          Add question
        </Button>
      </form>
    </Dialog>
  );
}
