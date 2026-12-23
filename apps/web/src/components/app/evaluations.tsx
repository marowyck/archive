"use client";

import Link from "next/link";
import { Fragment, useState } from "react";
import { api, query, refresh, useApi } from "@/lib/api";
import { best, describe, formatMetric, GROUPS, METRICS } from "@/lib/evaluation";
import type { DetailedEvaluation, Evaluation, EvaluationResult } from "@/lib/types";
import { cn, duration, formatDate, formatNumber, plural } from "@/lib/utils";
import { useWorkspace } from "@/lib/workspace";
import { Button } from "../ui/button";
import { ConfirmDialog, Dialog } from "../ui/dialog";
import { Check } from "../ui/field";
import { Failure, Loading, Panel } from "../ui/panel";
import { Table, Td, Th } from "../ui/table";

const MOST = 6;

/** One column for each run, so configurations are read side by side. */
export function Evaluations({ evaluations }: { evaluations: Evaluation[] }) {
  const { api: path, canEdit } = useWorkspace();
  const [open, setOpen] = useState<string>();
  const [removing, setRemoving] = useState<string>();
  const [all, setAll] = useState(false);
  if (evaluations.length === 0) return null;
  const shown = all ? evaluations : evaluations.slice(0, MOST);
  const outdated = shown.some((e) => (e.metrics.outdated ?? 0) > 0);
  return (
    <Panel title="Evaluations" aside={evaluations.length > MOST && <Button size="sm" variant="quiet" onClick={() => setAll(!all)}>{all ? "Show the last ones" : `Show all ${evaluations.length}`}</Button>} flush>
      <Table label="Evaluations">
        <thead>
          <tr>
            <Th className="sticky left-0 bg-panel bg-clip-padding">
              <span className="sr-only">Measure</span>
            </Th>
            {shown.map((e) => (
              <th key={e.id} scope="col" className="min-w-44 px-4 py-3 text-left align-top font-normal">
                <span className="block text-ink">{e.name || describe(e)}</span>
                {e.name && <span className="block text-[11px] text-muted">{describe(e)}</span>}
                <span className="block text-[11px] text-muted">{formatDate(e.created_at)}</span>
                <State evaluation={e} />
                <span className="-ml-2 mt-1 flex">
                  {(e.status === "done" || e.progress > 0) && (
                    <Button size="sm" variant="quiet" onClick={() => setOpen(e.id)}>
                      Questions
                    </Button>
                  )}
                  {canEdit && (
                    <Button size="sm" variant="quiet" onClick={() => setRemoving(e.id)}>
                      {e.status === "waiting" || e.status === "running" ? "Stop" : "Delete"}
                    </Button>
                  )}
                </span>
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {GROUPS.map(([group, metrics]) => {
            const measured = metrics.filter((m) => shown.some((e) => typeof e.metrics[m] === "number"));
            return (
              measured.length > 0 && (
                <Fragment key={group}>
                  <tr>
                    <th scope="colgroup" colSpan={shown.length + 1} className="px-4 pb-1.5 pt-4 text-left font-normal text-muted">
                      {group}
                    </th>
                  </tr>
                  {measured.map((metric) => {
                    const top = best(metric, shown);
                    return (
                      <tr key={metric}>
                        <th scope="row" title={METRICS[metric].explanation} className="sticky left-0 min-w-32 bg-panel bg-clip-padding px-4 py-2 text-left font-normal">
                          {METRICS[metric].name}
                        </th>
                        {shown.map((e) => {
                          const value = e.metrics[metric];
                          return (
                            <Td key={e.id}>
                              <span className="flex items-center gap-3">
                                <span className={cn("figures w-14 shrink-0", value !== null && value !== undefined && value === top ? "text-mint" : value === undefined || value === null ? "text-muted" : "")}>
                                  {formatMetric(metric, value)}
                                  {value === top && top !== undefined && <span className="sr-only"> (best)</span>}
                                </span>
                                {METRICS[metric].share && typeof value === "number" && (
                                  <span aria-hidden className="h-1 w-full max-w-24 bg-raised">
                                    <span className="block h-full bg-lavender" style={{ width: `${value * 100}%` }} />
                                  </span>
                                )}
                              </span>
                            </Td>
                          );
                        })}
                      </tr>
                    );
                  })}
                </Fragment>
              )
            );
          })}
          <tr>
            <th scope="row" className="sticky left-0 bg-panel bg-clip-padding px-4 py-2 text-left font-normal text-muted">
              Index
            </th>
            {shown.map((e) => (
              <Td key={e.id} className="text-muted">
                {e.corpus.passages ? `${plural(e.corpus.passages, "passage")}, ${e.corpus.average_tokens} tokens on average` : "n/a"}
              </Td>
            ))}
          </tr>
        </tbody>
      </Table>
      <dl className="grid gap-x-6 gap-y-1 border-t px-4 py-3 text-[11px] text-muted sm:grid-cols-2">
        {GROUPS.flatMap(([, metrics]) => metrics)
          .filter((m) => METRICS[m].share && shown.some((e) => typeof e.metrics[m] === "number"))
          .map((m) => (
            <div key={m}>
              <dt className="inline text-ink">{METRICS[m].name}: </dt>
              <dd className="inline">{METRICS[m].explanation}</dd>
            </div>
          ))}
      </dl>
      {outdated && <p className="border-t px-4 py-3 text-xs">Some expected quotations are no longer in the documents. Those questions do not count for searches until you write them again.</p>}
      {open && <Results id={open} onClose={() => setOpen(undefined)} />}
      <ConfirmDialog
        open={Boolean(removing)}
        onOpenChange={() => setRemoving(undefined)}
        title="Delete this evaluation?"
        description="Its measures are deleted. If it is still running, it stops."
        action="Delete evaluation"
        onConfirm={async () => {
          await api.delete(`${path}/evaluations/${removing}`);
          await refresh(`${path}/datasets`);
        }}
      />
    </Panel>
  );
}

function State({ evaluation: e }: { evaluation: Evaluation }) {
  if (e.status === "failed") return <span className="block text-critical">Failed. {e.error}</span>;
  if (e.status === "waiting") return <span role="status" className="block text-lavender">Preparing a copy</span>;
  if (e.status === "running")
    return (
      <span role="status" className="block text-lavender">
        {e.progress} of {plural(e.total, "question")}
      </span>
    );
  return <span className="block text-[11px] text-muted">{duration(e.started_at, e.finished_at)}</span>;
}

const isWrong = (r: EvaluationResult) => (r.recall !== undefined && r.recall < 1) || r.refused === 0 || (r.citation_accuracy ?? 1) < 1;

function Results({ id, onClose }: { id: string; onClose: () => void }) {
  const { api: path } = useWorkspace();
  const { data, error } = useApi<DetailedEvaluation>(`${path}/evaluations/${id}`);
  const [wrong, setWrong] = useState(false);
  const shown = data?.results.filter((r) => !wrong || isWrong(r)) ?? [];
  return (
    <Dialog open onOpenChange={onClose} title={data ? data.name || describe(data) : "Questions"} wide>
      {error && <Failure message={error.message} />}
      {!data && !error && <Loading />}
      {data && (
        <>
          <p className="mb-4 text-xs text-muted">
            {[data.models.embedding, data.models.reranker, data.models.answers].filter(Boolean).join(", ")}. {plural(data.corpus.documents ?? 0, "document")}, {formatNumber(data.corpus.passages)} passages.
          </p>
          <Check label="Only questions with a problem" checked={wrong} onChange={(e) => setWrong(e.target.checked)} />
          <ol className="mt-4 divide-y border-y">
            {shown.map((r) => (
              <Result key={r.case} result={r} />
            ))}
          </ol>
          {shown.length === 0 && <p className="mt-4 text-muted">Every question went well.</p>}
        </>
      )}
    </Dialog>
  );
}

const OUTCOMES: Record<string, string> = { answered: "Answered", insufficient: "Refused: not enough evidence", unverified: "Hidden: no quotation could be found in the sources" };

function Result({ result: r }: { result: EvaluationResult }) {
  const { page } = useWorkspace();
  const place = r.found.findIndex((f) => f.relevant);
  return (
    <li className="space-y-2 py-4">
      <p>{r.question}</p>
      {r.expected_answer && <p className="text-xs text-muted">Expected: {r.expected_answer}</p>}
      {r.answerable && (
        <p className="text-xs">
          {r.missing > 0 ? "The expected words are no longer in the document." : place < 0 ? "The expected passage was not found." : `The expected passage was number ${place + 1}.`}
        </p>
      )}
      <ol className="flex flex-wrap gap-1.5" aria-label="Passages found">
        {r.found.map((f, i) => (
          <li key={i}>
            <Link
              href={`${page}/documents/${f.document_id}${query({ at: `${f.start}-${f.end}` })}`}
              title={f.title}
              aria-label={`Passage ${i + 1}, ${f.title}${f.relevant ? ", expected" : ""}`}
              className={cn("figures grid size-7 place-items-center border text-[11px]", f.relevant ? "border-mint text-mint" : "border-line text-muted hover:border-edge")}
            >
              {i + 1}
            </Link>
          </li>
        ))}
      </ol>
      {r.status && (
        <div className={cn("border-l-2 pl-3 text-xs", r.refused === 0 ? "border-critical" : "border-edge")}>
          <p className="text-muted">{OUTCOMES[r.status] ?? r.status}</p>
          {r.statements?.map((s) => (
            <p key={s.text} className="reading text-base">
              {s.text}
            </p>
          ))}
          {r.judge_error && <p className="text-muted">The judge did not answer. {r.judge_error}</p>}
        </div>
      )}
    </li>
  );
}
