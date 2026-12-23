"use client";

import { useState } from "react";
import { api, refresh, useApi } from "@/lib/api";
import type { Chunking, LanguageModel } from "@/lib/types";
import { useWorkspace } from "@/lib/workspace";
import { Button } from "../ui/button";
import { Dialog } from "../ui/dialog";
import { Check, Field, FormError, Input, Select } from "../ui/field";
import { useAction } from "../ui/use-action";
import { STRATEGIES } from "./index-settings";

/** One configuration to try. It runs on a copy, so nothing in the workspace changes. */
export function NewEvaluation({ set, onClose }: { set: string; onClose: () => void }) {
  const { api: path } = useWorkspace();
  const model = useApi<LanguageModel>(`${path}/model`).data;
  const [strategy, setStrategy] = useState("");
  const [answers, setAnswers] = useState(false);
  const start = useAction(async (form: FormData) => {
    const on = (name: string) => form.get(name) === "on";
    const chunking = strategy ? { strategy, size: Number(form.get("size")), overlap: Number(form.get("overlap")) } : null;
    await api.post(`${path}/datasets/${set}/evaluations`, {
      name: String(form.get("name")),
      mode: form.get("mode"),
      k: Number(form.get("k")),
      rerank: on("rerank"),
      answers,
      judge: answers && on("judge"),
      chunking,
    });
    await refresh(`${path}/datasets`);
    onClose();
  });
  return (
    <Dialog open onOpenChange={onClose} title="Run evaluation" description="It uses a copy of the index. Your documents and searches stay as they are." wide>
      <form
        className="space-y-4"
        onSubmit={(event) => {
          event.preventDefault();
          void start.run(new FormData(event.currentTarget));
        }}
      >
        <FormError message={start.error} />
        <Field label="Name (optional)">{(props) => <Input name="name" maxLength={100} {...props} />}</Field>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Search">
            {(props) => (
              <Select name="mode" defaultValue="hybrid" {...props}>
                <option value="hybrid">By meaning and words</option>
                <option value="semantic">By meaning</option>
                <option value="keyword">By words</option>
              </Select>
            )}
          </Field>
          <Field label="Passages to look at">{(props) => <Input name="k" type="number" min={1} max={20} required defaultValue={5} {...props} />}</Field>
        </div>
        <Field label="Split documents" hint={strategy ? STRATEGIES[strategy as Chunking["strategy"]][1] : undefined}>
          {(props) => (
            <Select value={strategy} onChange={(e) => setStrategy(e.target.value)} {...props}>
              <option value="">As they are now</option>
              {Object.entries(STRATEGIES).map(([value, [name]]) => (
                <option key={value} value={value}>
                  {name}
                </option>
              ))}
            </Select>
          )}
        </Field>
        {strategy && (
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label="Largest passage, in tokens">{(props) => <Input name="size" type="number" min={64} max={450} required defaultValue={320} {...props} />}</Field>
            <Field label="Repeated between passages">{(props) => <Input name="overlap" type="number" min={0} max={200} required defaultValue={40} {...props} />}</Field>
          </div>
        )}
        <Check name="rerank" label="Put the first passages in order with a second model" />
        {model?.provider ? (
          <>
            <Check label={`Write each answer with ${model.name}`} checked={answers} onChange={(e) => setAnswers(e.target.checked)} />
            {answers && <Check name="judge" label="Let the same model judge the answers. Its opinion can be wrong." />}
          </>
        ) : (
          <p className="text-xs text-muted">Only searches can be measured, because no language model is set up.</p>
        )}
        <Button type="submit" variant="primary" busy={start.busy}>
          Run evaluation
        </Button>
      </form>
    </Dialog>
  );
}
