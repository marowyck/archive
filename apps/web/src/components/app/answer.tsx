"use client";

import { Copy, RotateCcw, ThumbsDown, ThumbsUp } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { toast } from "sonner";
import { api, query } from "@/lib/api";
import { milliseconds, place } from "@/lib/documents";
import type { Answer, Citation, Statement } from "@/lib/types";
import { cn, formatNumber, plural } from "@/lib/utils";
import { useWorkspace } from "@/lib/workspace";
import { EvidenceMap } from "../micro/evidence-map";
import { KindIcon } from "../micro/kind-icon";
import { Button } from "../ui/button";
import { Dialog } from "../ui/dialog";
import { Field, FormError, Textarea } from "../ui/field";
import { useAction } from "../ui/use-action";

export interface Progress {
  step: string;
  draft: string;
}

const STEPS = [
  ["searching", "Finding passages"],
  ["writing", "Writing"],
  ["checking", "Checking quotations"],
] as const;

const NOTES: Record<string, [string, string]> = {
  insufficient: ["Not enough evidence", "The documents do not have enough to answer this. Try other words, or a wider scope."],
  unverified: ["Answer withheld", "The model wrote an answer, but none of its quotations are in your documents. Archive does not show an answer that it cannot prove."],
  stopped: ["Stopped", "You stopped this answer before the end."],
};

const PROBLEMS = {
  no_source: "No source for this sentence",
  wrong_quote: "The quotation for this sentence is not in the documents",
  number: "This sentence has a number that is not in its sources",
  name: "This sentence has a name that is not in its sources",
};

export function AnswerView({ answer, progress, last, onAgain, onChange }: { answer: Answer; progress?: Progress; last: boolean; onAgain: () => void; onChange: () => void }) {
  const [active, setActive] = useState<number>();
  return (
    <article aria-label={answer.question} className="border-t py-8 first:border-t-0 first:pt-0">
      <h2 className="display break-words text-2xl sm:text-[2rem]">{answer.question}</h2>
      {answer.kind === "question" && answer.searched && answer.searched !== answer.question && (
        <p className="mt-2 text-xs text-muted">Searched for “{answer.searched}”</p>
      )}
      <div className="mt-5">
        {answer.status === "working" && <Working progress={progress} summary={answer.kind === "summary"} />}
        {answer.status === "failed" && (
          <p role="alert" className="border-l-2 border-critical pl-3">
            {answer.error}
          </p>
        )}
        {NOTES[answer.status] && (
          <div className="border-l-2 border-edge pl-4">
            <p className="font-medium">{NOTES[answer.status][0]}</p>
            <p className="mt-1 max-w-xl text-muted">{NOTES[answer.status][1]}</p>
          </div>
        )}
        {answer.status === "answered" && (
          <div className="grid grid-cols-1 gap-8 lg:grid-cols-[minmax(0,1fr)_19rem]">
            <div className="reading max-w-[40rem] space-y-3 text-lg leading-relaxed">
              {answer.statements.map((statement, i) => (
                <Sentence key={i} statement={statement} citations={answer.citations} active={active} onActive={setActive} />
              ))}
            </div>
            <Sources answer={answer} active={active} onActive={setActive} />
          </div>
        )}
      </div>
      {answer.status !== "working" && <Actions answer={answer} last={last} onAgain={onAgain} onChange={onChange} />}
    </article>
  );
}

function Working({ progress, summary }: { progress?: Progress; summary: boolean }) {
  const current = STEPS.findIndex(([name]) => name === (progress?.step === "reading" ? "searching" : progress?.step));
  return (
    <div>
      <ol role="status" className="flex flex-wrap gap-x-6 gap-y-1 text-xs">
        {STEPS.map(([name, text], i) => (
          <li key={name} aria-current={i === current ? "step" : undefined} className={cn("flex items-center gap-2", i === current ? "text-ink" : "text-muted")}>
            <span aria-hidden className={cn("size-2 border border-current", i < current && "bg-mint", i === current && "pulse-line bg-lavender")} />
            {summary && i === 0 ? "Reading the document" : text}
          </li>
        ))}
      </ol>
      {progress?.draft && (
        <div className="mt-5">
          <p className="mb-2 text-xs text-apricot">Draft. Its sources are checked at the end.</p>
          <p className="reading max-w-[40rem] text-lg leading-relaxed text-muted">{progress.draft}</p>
        </div>
      )}
    </div>
  );
}

function useCitationLink() {
  const { page } = useWorkspace();
  return (c: Citation) => (c.document_id ? `${page}/documents/${c.document_id}${query({ version: c.version_id, at: `${c.start}-${c.end}` })}` : null);
}

function where(citation: Citation) {
  return [place(citation, citation.kind), citation.section.at(-1)].filter(Boolean).join(" / ");
}

function Sentence({ statement, citations, active, onActive }: { statement: Statement; citations: Citation[]; active?: number; onActive: (number?: number) => void }) {
  const link = useCitationLink();
  const proven = statement.citations.length > 0;
  return (
    <div>
      <p className={cn(!proven && "text-muted underline decoration-edge decoration-dashed underline-offset-4")}>
        {statement.text}
        {statement.citations.map((number) => {
          const citation = citations.find((c) => c.number === number);
          const href = citation && link(citation);
          const style = cn("figures ml-1 inline-block min-w-6 border px-1 text-center font-mono text-[11px] no-underline", active === number ? "border-apricot bg-apricot text-ground" : "border-apricot/60 text-apricot");
          const events = { onMouseEnter: () => onActive(number), onMouseLeave: () => onActive(), onFocus: () => onActive(number), onBlur: () => onActive() };
          return href ? (
            <Link key={number} href={href} className={style} aria-label={`Source ${number}: ${citation.title}, ${where(citation)}`} {...events}>
              {number}
            </Link>
          ) : (
            <span key={number} className={style}>
              {number}
            </span>
          );
        })}
      </p>
      {statement.problems.map((problem) => (
        <p key={problem} className="mt-1 font-mono text-[11px] text-apricot">
          {PROBLEMS[problem]}
        </p>
      ))}
    </div>
  );
}

function Sources({ answer, active, onActive }: { answer: Answer; active?: number; onActive: (number?: number) => void }) {
  const link = useCitationLink();
  return (
    <aside aria-label="Sources">
      <EvidenceMap answer={answer} active={active} />
      <ol className="mt-4 divide-y border-y">
        {answer.citations.map((citation) => {
          const href = link(citation);
          const content = (
            <>
              <span className={cn("figures mt-0.5 h-fit min-w-6 border border-apricot px-1 text-center text-[11px]", active === citation.number ? "bg-apricot text-ground" : "text-apricot")}>{citation.number}</span>
              <span className="min-w-0 flex-1">
                <span className="reading line-clamp-4 block break-words text-[15px] leading-snug">{citation.quote ? `“${citation.quote}”` : "The source was deleted."}</span>
                <span className="mt-1.5 flex items-start gap-2 text-[11px] text-muted">
                  <KindIcon kind={citation.kind} className="h-4 w-3.5 shrink-0" />
                  <span className="min-w-0 break-words">
                    {[citation.title, where(citation)].filter(Boolean).join(", ")}
                    {citation.outdated && <span className="block text-apricot">From an earlier version</span>}
                  </span>
                </span>
              </span>
            </>
          );
          return (
            <li key={citation.number} onMouseEnter={() => onActive(citation.number)} onMouseLeave={() => onActive()}>
              {href ? (
                <Link href={href} className="flex gap-3 py-3 hover:bg-panel">
                  {content}
                </Link>
              ) : (
                <div className="flex gap-3 py-3">{content}</div>
              )}
            </li>
          );
        })}
      </ol>
    </aside>
  );
}

function Actions({ answer, last, onAgain, onChange }: { answer: Answer; last: boolean; onAgain: () => void; onChange: () => void }) {
  const { api: path } = useWorkspace();
  const [commenting, setCommenting] = useState(false);
  const { run, busy, error } = useAction(async (value: 1 | -1 | null, note = "") => {
    await api.put(`${path}/answers/${answer.id}/feedback`, { value, note });
    setCommenting(false);
    onChange();
  });
  const answered = answer.status === "answered";

  async function copy() {
    const text = answer.statements.map((s) => s.text + s.citations.map((n) => ` [${n}]`).join("")).join("\n");
    const sources = answer.citations.map((c) => `[${c.number}] ${[c.title, where(c)].filter(Boolean).join(", ")}: “${c.quote}”`).join("\n");
    await navigator.clipboard.writeText(`${text}\n\n${sources}`);
    toast("Copied with its sources");
  }

  return (
    <footer className="mt-6 flex flex-wrap items-center gap-x-1 gap-y-2 text-[11px] text-muted">
      {last && (
        <Button size="sm" variant="quiet" onClick={onAgain}>
          <RotateCcw /> Write again
        </Button>
      )}
      {answered && (
        <>
          <Button size="sm" variant="quiet" onClick={copy}>
            <Copy /> Copy
          </Button>
          <Button size="icon" variant="quiet" aria-label="Good answer" aria-pressed={answer.feedback === 1} disabled={busy} onClick={() => run(answer.feedback === 1 ? null : 1)} className={cn("size-8", answer.feedback === 1 && "text-mint")}>
            <ThumbsUp />
          </Button>
          <Button size="icon" variant="quiet" aria-label="Bad answer" aria-pressed={answer.feedback === -1} disabled={busy} onClick={() => (answer.feedback === -1 ? run(null) : setCommenting(true))} className={cn("size-8", answer.feedback === -1 && "text-critical")}>
            <ThumbsDown />
          </Button>
        </>
      )}
      {answer.model && (
        <p className="px-2.5">
          {answer.model}, read {plural(answer.passages_read, "passage")}
          {answer.passages_total !== null && answer.passages_total > answer.passages_read && ` of ${answer.passages_total}`}, {formatNumber(answer.input_tokens + answer.output_tokens)} tokens, {milliseconds(answer.timings.total ?? null)}
          {answer.cost_usd !== null && `, $${answer.cost_usd.toFixed(4)}`}
        </p>
      )}
      <Dialog open={commenting} onOpenChange={setCommenting} title="What was wrong?" description="Your comment stays in this Archive.">
        <form
          onSubmit={(event) => {
            event.preventDefault();
            void run(-1, String(new FormData(event.currentTarget).get("note")));
          }}
        >
          <FormError message={error} />
          <Field label="Comment (optional)">
            {(props) => <Textarea {...props} name="note" rows={3} maxLength={1000} />}
          </Field>
          <div className="mt-4 flex justify-end">
            <Button type="submit" variant="primary" busy={busy}>
              Send
            </Button>
          </div>
        </form>
      </Dialog>
    </footer>
  );
}
