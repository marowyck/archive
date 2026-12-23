"use client";

import Link from "next/link";
import { useState } from "react";
import { query, useApi } from "@/lib/api";
import { fileSize, milliseconds } from "@/lib/documents";
import type { Analytics, StageTime } from "@/lib/types";
import { cn, formatDate, formatNumber, label, plural } from "@/lib/utils";
import { useWorkspace } from "@/lib/workspace";
import { KindIcon } from "../micro/kind-icon";
import { Failure, Loading, PageHeader, Panel, Stat, StatRow } from "../ui/panel";
import { Table, Td, Th } from "../ui/table";
import { DailyChart } from "./daily-chart";
import { PastSearches } from "./past-searches";

const RANGES = [7, 30, 90];

export function AnalyticsPage() {
  const { api: path } = useWorkspace();
  const [days, setDays] = useState(30);
  const { data, error, isValidating, mutate } = useApi<Analytics>(`${path}/analytics${query({ days })}`, { keepPreviousData: true });
  return (
    <>
      <PageHeader title="Analytics" description="How this workspace is used, how long each stage takes, and what went wrong." />
      {error && <Failure message={error.message} onRetry={() => mutate()} />}
      {!data && !error && <Loading />}
      {data && (
        <div className="space-y-6">
          <Contents data={data} />
          <div role="group" aria-label="Period" className="flex gap-1">
            {RANGES.map((range) => (
              <button key={range} type="button" aria-pressed={days === range} onClick={() => setDays(range)} className={cn("h-8 rounded-md border px-3 text-xs", days === range ? "border-lavender text-ink" : "text-muted hover:border-edge hover:text-ink")}>
                {range} days
              </button>
            ))}
          </div>
          <div className={cn("space-y-6 transition-opacity", isValidating && data.days !== days && "opacity-50")}>
            <Use data={data} />
            <div className="grid grid-cols-1 items-start gap-6 xl:grid-cols-2">
              <Processing data={data} />
              <Panel title="Time of a search" aside={plural(data.searches.total, "search", "searches")}>
                <Times stages={data.searches.stages} empty="No search in this period." />
                {data.searches.total > 0 && (
                  <p className="mt-4 text-xs text-muted">
                    {plural(data.searches.empty, "search", "searches")} found nothing. {plural(data.searches.warned, "search", "searches")} had a warning.
                  </p>
                )}
              </Panel>
              <Answers data={data} />
              <Failures data={data} />
            </div>
          </div>
          <PastSearches />
        </div>
      )}
    </>
  );
}

function Contents({ data: { contents } }: { data: Analytics }) {
  return (
    <StatRow className="grid-cols-2 lg:grid-cols-4">
      <Stat label="Documents" value={formatNumber(contents.documents)} note={plural(contents.versions, "version")} />
      <Stat label="Passages" value={formatNumber(contents.passages)} note={plural(contents.vectors, "vector")} />
      <Stat label="Entities" value={formatNumber(contents.entities)} note="In the graph" />
      <Stat label="Original files" value={fileSize(contents.bytes)} note="Equal files count once" />
    </StatRow>
  );
}

function Use({ data }: { data: Analytics }) {
  const charts = [
    ["Searches", "searches"],
    ["Answers", "answers"],
    ["New documents", "documents"],
  ] as const;
  return (
    <section aria-label="Use of each day">
      <StatRow className="lg:grid-cols-3">
        {charts.map(([title, name]) => (
          <DailyChart key={name} title={title} days={data.daily.map((d) => ({ day: d.day, value: d[name] }))} />
        ))}
      </StatRow>
      <details className="border border-t-0 px-4 py-2.5 text-xs">
        <summary className="text-muted hover:text-ink">Show these numbers as a table</summary>
        <div className="max-h-80 overflow-y-auto">
          <Table label="Use of each day">
            <thead>
              <tr>
                <Th>Day</Th>
                {charts.map(([title]) => (
                  <Th key={title} right>
                    {title}
                  </Th>
                ))}
              </tr>
            </thead>
            <tbody>
              {data.daily.toReversed().map((d) => (
                <tr key={d.day}>
                  <Td>{d.day}</Td>
                  {charts.map(([title, name]) => (
                    <Td key={title} right>
                      {formatNumber(d[name])}
                    </Td>
                  ))}
                </tr>
              ))}
            </tbody>
          </Table>
        </div>
      </details>
    </section>
  );
}

/** The bar is the usual time. The thin line reaches the time that 19 of 20 stay under. */
function Times({ stages, empty }: { stages: StageTime[]; empty: string }) {
  if (stages.length === 0) return <p className="text-muted">{empty}</p>;
  const longest = Math.max(1, ...stages.map((s) => s.slow_ms ?? 0));
  const width = (value: number | null) => `${((value ?? 0) / longest) * 100}%`;
  return (
    <table className="w-full text-xs">
      <thead>
        <tr className="text-left text-[11px] text-muted">
          <th scope="col" className="pb-2 font-normal">Stage</th>
          <th aria-hidden className="w-full" />
          <th scope="col" className="whitespace-nowrap pb-2 pl-3 text-right font-normal">Usual</th>
          <th scope="col" className="whitespace-nowrap pb-2 pl-3 text-right font-normal">19 of 20</th>
        </tr>
      </thead>
      <tbody>
        {stages.map((stage) => (
          <tr key={stage.name}>
            <th scope="row" className="whitespace-nowrap py-1 pr-4 text-left font-normal">
              {label(stage.name)}
            </th>
            <td aria-hidden>
              <span className="relative block h-2.5">
                <span className="absolute left-0 top-1/2 h-px bg-edge" style={{ width: width(stage.slow_ms) }} />
                <span className="absolute inset-y-0 left-0 rounded-r-[4px] bg-chart" style={{ width: `max(2px, ${width(stage.usual_ms)})` }} />
              </span>
            </td>
            <td className="figures whitespace-nowrap pl-3 text-right">{milliseconds(stage.usual_ms)}</td>
            <td className="figures whitespace-nowrap pl-3 text-right text-muted">{milliseconds(stage.slow_ms)}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

function Processing({ data }: { data: Analytics }) {
  const { graph } = data;
  const failed = data.processing.reduce((sum, step) => sum + step.failed, 0);
  const stages: StageTime[] = graph.done > 0 ? [...data.processing, { name: "read_passage_for_graph", usual_ms: graph.usual_ms, slow_ms: graph.slow_ms }] : data.processing;
  return (
    <Panel title="Time to process a document" aside={failed > 0 && plural(failed, "failed step")}>
      <Times stages={stages} empty="No document was processed in this period." />
    </Panel>
  );
}

const STATUSES: Record<string, string> = {
  answered: "Answered with sources",
  insufficient: "Not enough evidence",
  unverified: "Hidden, no quotation was real",
  stopped: "Stopped",
  failed: "Failed",
  working: "Being written",
};

function Answers({ data: { answers } }: { data: Analytics }) {
  const total = Object.values(answers.by_status).reduce((a, b) => a + b, 0);
  return (
    <Panel title="Answers" aside={plural(total, "answer")}>
      <Times stages={answers.stages} empty="No answer in this period." />
      {total > 0 && (
        <>
          <dl className="mt-5 grid grid-cols-[1fr_auto] gap-y-1 border-t pt-4 text-xs">
            {Object.entries(STATUSES)
              .filter(([status]) => answers.by_status[status])
              .map(([status, name]) => (
                <div key={status} className="contents">
                  <dt>{name}</dt>
                  <dd className="figures text-right">{formatNumber(answers.by_status[status])}</dd>
                </div>
              ))}
            <dt className="text-muted">Marked as good, as bad</dt>
            <dd className="figures text-right text-muted">
              {answers.good}, {answers.bad}
            </dd>
          </dl>
          <ul className="mt-4 space-y-2 border-t pt-4 text-xs">
            {answers.models.map((m) => (
              <li key={m.model}>
                <p className="break-words">{m.model}</p>
                <p className="text-muted">
                  {plural(m.answers, "answer")}, {formatNumber(m.input_tokens)} tokens read, {formatNumber(m.output_tokens)} written
                  {m.cost_usd !== null && `, US$ ${m.cost_usd.toFixed(2)}`}
                </p>
              </li>
            ))}
          </ul>
        </>
      )}
    </Panel>
  );
}

function Failures({ data }: { data: Analytics }) {
  const { page } = useWorkspace();
  return (
    <Panel title="Documents that failed" flush>
      {data.failures.length === 0 && <p className="p-4 text-muted">None. The newest version of every document is fine.</p>}
      <ul className="divide-y text-xs">
        {data.failures.map((f) => (
          <li key={f.id}>
            <Link href={`${page}/documents/${f.id}`} className="flex gap-3 px-4 py-3 hover:bg-raised">
              <KindIcon kind={f.kind} className="mt-0.5 size-4 shrink-0" />
              <span className="min-w-0">
                <span className="block break-words">{f.title}</span>
                <span className="block text-critical">{f.error}</span>
                <span className="block text-[11px] text-muted">{formatDate(f.at)}</span>
              </span>
            </Link>
          </li>
        ))}
      </ul>
    </Panel>
  );
}
