"use client";

import { useState } from "react";
import { toast } from "sonner";
import { api, refresh, useApi } from "@/lib/api";
import type { Chunking, IndexStatus } from "@/lib/types";
import { formatNumber, plural } from "@/lib/utils";
import { useWorkspace } from "@/lib/workspace";
import { Button } from "../ui/button";
import { ConfirmDialog } from "../ui/dialog";
import { Field, FormError, Input, Select } from "../ui/field";
import { Failure, Loading, Panel } from "../ui/panel";
import { useAction } from "../ui/use-action";

export const STRATEGIES: Record<Chunking["strategy"], [name: string, description: string]> = {
  structural: ["By structure", "Follows headings, paragraphs, slides and tables. Best for most documents."],
  semantic: ["By meaning", "Cuts where the subject changes. Good for long text without headings, and slower to process."],
  recursive: ["By size, at natural breaks", "Fills each passage, and prefers to cut between paragraphs or sentences."],
  fixed: ["Fixed size", "Cuts at the limit, even inside a sentence. Mostly useful to compare with the others."],
};

/** How documents are split. A change waits until the owner rebuilds. */
export function IndexSettings() {
  const { api: path } = useWorkspace();
  const { data, error } = useApi<IndexStatus>(`${path}/index`);
  if (error) return <Failure message={error.message} />;
  if (!data) return <Loading rows={3} />;
  return <Settings key={JSON.stringify(data.chunking)} status={data} />;
}

function Settings({ status }: { status: IndexStatus }) {
  const { api: path } = useWorkspace();
  const [strategy, setStrategy] = useState(status.chunking.strategy);
  const [rebuilding, setRebuilding] = useState(false);
  const save = useAction(async (form: FormData) => {
    await api.put(`${path}/index`, { strategy, size: Number(form.get("size")), overlap: Number(form.get("overlap")) });
    await refresh(path);
    toast("Index settings saved");
  });
  return (
    <Panel title="Search index" aside={plural(status.passages, "passage")}>
      <form
        className="space-y-4"
        onSubmit={(event) => {
          event.preventDefault();
          void save.run(new FormData(event.currentTarget));
        }}
      >
        <FormError message={save.error} />
        <Field label="Split documents" hint={STRATEGIES[strategy][1]}>
          {(props) => (
            <Select value={strategy} onChange={(e) => setStrategy(e.target.value as Chunking["strategy"])} {...props}>
              {Object.entries(STRATEGIES).map(([value, [name]]) => (
                <option key={value} value={value}>
                  {name}
                </option>
              ))}
            </Select>
          )}
        </Field>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Largest passage, in tokens">{(props) => <Input name="size" type="number" min={64} max={450} required defaultValue={status.chunking.size} {...props} />}</Field>
          <Field label="Repeated between passages">{(props) => <Input name="overlap" type="number" min={0} max={200} required defaultValue={status.chunking.overlap} {...props} />}</Field>
        </div>
        <div className="flex flex-wrap items-center gap-3">
          <Button type="submit" busy={save.busy}>
            Save index settings
          </Button>
          {status.documents > 0 && (
            <Button variant="quiet" onClick={() => setRebuilding(true)}>
              Rebuild index
            </Button>
          )}
        </div>
      </form>
      <p className="mt-4 border-t pt-3 text-xs text-muted">
        {status.model ? `${status.model.name}, ${formatNumber(status.model.dimensions)} dimensions` : "No documents indexed yet"}
        {status.outdated_documents > 0 && `. ${plural(status.outdated_documents, "document uses", "documents use")} earlier settings until you rebuild.`}
      </p>
      <ConfirmDialog
        open={rebuilding}
        onOpenChange={setRebuilding}
        title="Rebuild the index?"
        description={`Archive will split and index ${plural(status.documents, "document")} again with the saved settings. Search keeps working with the current passages until each document is ready.`}
        action="Rebuild index"
        onConfirm={async () => {
          await api.post(`${path}/index/rebuild`);
          await refresh(path);
        }}
      />
    </Panel>
  );
}
