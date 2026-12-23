"use client";

import Link from "next/link";
import { useState } from "react";
import { query, useApi } from "@/lib/api";
import { milliseconds } from "@/lib/documents";
import type { PastSearch, SearchTrace } from "@/lib/types";
import { formatDate, formatNumber, label, plural } from "@/lib/utils";
import { useWorkspace } from "@/lib/workspace";
import { Dialog } from "../ui/dialog";
import { Check } from "../ui/field";
import { Failure, Loading, Panel } from "../ui/panel";
import { Table, Td, Th } from "../ui/table";
import { Quote } from "./quote";

const OUTCOMES: Record<string, string> = { answered: "Answered", insufficient: "Not enough evidence", unverified: "Hidden, not verified", failed: "Failed", stopped: "Stopped", working: "Being written" };

/** Your own questions, to find out why one of them went wrong. */
export function PastSearches() {
  const { api: path } = useWorkspace();
  const [problems, setProblems] = useState(false);
  const [open, setOpen] = useState<string>();
  const { data, error } = useApi<PastSearch[]>(`${path}/searches${query({ problems: problems ? "true" : "" })}`, { keepPreviousData: true });
  return (
    <Panel title="Your last questions" aside={<Check label="Only those with a problem" checked={problems} onChange={(e) => setProblems(e.target.checked)} />} flush>
      {error && <Failure message={error.message} />}
      {!data && !error && <Loading rows={3} />}
      {data?.length === 0 && <p className="p-4 text-muted">{problems ? "None of your last questions had a problem." : "Search or ask something, and it appears here. Other people do not see it."}</p>}
      {data && data.length > 0 && (
        <Table label="Your last questions">
          <thead>
            <tr>
              <Th>Question</Th>
              <Th>Result</Th>
              <Th right>Passages</Th>
              <Th right>Search time</Th>
              <Th>When</Th>
            </tr>
          </thead>
          <tbody>
            {data.map((s) => (
              <tr key={s.id}>
                <Td className="min-w-56">
                  <button type="button" onClick={() => setOpen(s.id)} className="break-words text-left underline-offset-4 hover:underline">
                    {s.query}
                  </button>
                </Td>
                <Td className="whitespace-nowrap text-muted">
                  {s.answer ? OUTCOMES[s.answer] : "Search"}
                  {s.feedback === -1 && ", marked as bad"}
                </Td>
                <Td right>{s.results}</Td>
                <Td right>{milliseconds(s.total_ms)}</Td>
                <Td className="whitespace-nowrap text-muted">{formatDate(s.created_at)}</Td>
              </tr>
            ))}
          </tbody>
        </Table>
      )}
      {open && <Trace id={open} onClose={() => setOpen(undefined)} />}
    </Panel>
  );
}

function Trace({ id, onClose }: { id: string; onClose: () => void }) {
  const { api: path, page } = useWorkspace();
  const { data, error } = useApi<SearchTrace>(`${path}/searches/${id}`);
  const times = data && { ...data.timings, ...(data.answer && Object.fromEntries(Object.entries(data.answer.timings).map(([name, value]) => [`answer: ${name}`, value]))) };
  return (
    <Dialog open onOpenChange={onClose} title={data?.query ?? "Question"} wide>
      {error && <Failure message={error.message} />}
      {!data && !error && <Loading />}
      {data && times && (
        <div className="space-y-6 text-xs">
          {data.warnings.map((warning) => (
            <p key={warning} className="border-l-2 border-critical pl-3">
              {warning}
            </p>
          ))}
          {data.answer && (
            <section>
              <h3 className="tag mb-2">Answer</h3>
              <p>
                {OUTCOMES[data.answer.status] ?? data.answer.status}. {data.answer.model || "No model was used"}
                {data.answer.passages_read > 0 && ` read ${plural(data.answer.passages_read, "passage")}, ${formatNumber(data.answer.input_tokens)} tokens, and wrote ${formatNumber(data.answer.output_tokens)}`}.
              </p>
              {data.answer.error && <p className="text-critical">{data.answer.error}</p>}
              <Link href={`${page}/chat${query({ c: data.answer.conversation_id })}`} className="underline underline-offset-4">
                Open the conversation
              </Link>
            </section>
          )}
          <section>
            <h3 className="tag mb-2">Search</h3>
            <p className="text-muted">
              Compared {plural(data.candidates.semantic, "passage")} by meaning{data.models.embedding && ` with ${data.models.embedding}`} and {data.candidates.keyword} by words.
              {data.models.reranker && ` Then ${data.models.reranker} put the first ones in order.`}
            </p>
            {data.words.length > 0 && <p className="mt-1 text-muted">Words and their weight: {data.words.map((w) => `${w.text} ${w.weight.toFixed(1)}`).join(", ")}.</p>}
            <dl className="mt-3 grid grid-cols-[1fr_auto] gap-x-6 gap-y-1 sm:grid-cols-[1fr_auto_1fr_auto]">
              {Object.entries(times)
                // The total of the search goes last.
                .toSorted(([a], [b]) => Number(a === "total") - Number(b === "total"))
                .map(([name, value]) => (
                <div key={name} className="contents">
                  <dt className="text-muted">{label(name)}</dt>
                  <dd className="figures text-right">{milliseconds(value)}</dd>
                </div>
              ))}
            </dl>
          </section>
          <section>
            <h3 className="tag mb-3">Passages found</h3>
            {data.passages.length === 0 && <p className="text-muted">None.</p>}
            <ol className="space-y-4">
              {data.passages.map((p, i) => (
                <li key={i} className="grid grid-cols-[2rem_minmax(0,1fr)]">
                  <span className="dot text-xl leading-6 text-muted">{i + 1}</span>
                  <div>
                    {p.document_id && p.version_id && p.title ? <Quote item={{ ...p, document_id: p.document_id, version_id: p.version_id, title: p.title }} long /> : <p className="text-muted">This passage no longer exists.</p>}
                    <p className="mt-1.5 text-[11px] text-muted">
                      Meaning {p.semantic ? `#${p.semantic[0]} (${p.semantic[1].toFixed(2)})` : "n/a"}, words {p.keyword ? `#${p.keyword[0]}` : "n/a"}
                      {p.rerank !== null && `, reread ${p.rerank.toFixed(2)}`}
                      {p.version_id && !p.current && ". From an earlier version"}
                    </p>
                  </div>
                </li>
              ))}
            </ol>
          </section>
        </div>
      )}
    </Dialog>
  );
}
