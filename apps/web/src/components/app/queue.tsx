"use client";

import Link from "next/link";
import { useState } from "react";
import { toast } from "sonner";
import { api, query, refresh, useApi } from "@/lib/api";
import { isWorking, milliseconds } from "@/lib/documents";
import type { DetailedVersion, Step } from "@/lib/types";
import { cn, formatDate, label, plural } from "@/lib/utils";
import { useWorkspace } from "@/lib/workspace";
import { KindIcon } from "../micro/kind-icon";
import { StepStrip } from "../micro/step-strip";
import { Button } from "../ui/button";
import { Empty, Failure, Loading, PageHeader } from "../ui/panel";
import { StatusText } from "./status";

interface QueueData {
  counts: { working: number; failed: number; completed: number };
  items: (DetailedVersion & { title: string })[];
}

const TABS = [
  ["", "All"],
  ["working", "In progress"],
  ["failed", "Failed"],
  ["completed", "Completed"],
] as const;

export function Queue() {
  const { api: path } = useWorkspace();
  const [status, setStatus] = useState<string>("");
  const [limit, setLimit] = useState(30);
  const { data, error, mutate } = useApi<QueueData>(`${path}/queue${query({ status, limit })}`, {
    keepPreviousData: true,
    refreshInterval: (latest) => (latest?.counts.working ? 1500 : 10_000),
  });
  return (
    <>
      <PageHeader title="Processing" description="What happens to each file after you add it, step by step." />
      <div role="group" aria-label="Show" className="mb-4 flex flex-wrap gap-1">
        {TABS.map(([value, text]) => (
          <Button key={text} size="sm" variant={status === value ? "outline" : "quiet"} aria-pressed={status === value} onClick={() => setStatus(value)}>
            {text}
            {value && data && <span className="figures text-muted">{data.counts[value]}</span>}
          </Button>
        ))}
      </div>
      {error && <Failure message={error.message} onRetry={() => mutate()} />}
      {!data && !error && <Loading />}
      {data?.items.length === 0 && <Empty title="Nothing here" />}
      <ul className="border-t empty:hidden">
        {data?.items.map((version) => (
          <Row key={version.id} version={version} />
        ))}
      </ul>
      {data && data.items.length === limit && limit < 100 && (
        <Button className="mt-4" onClick={() => setLimit(100)}>
          Show more
        </Button>
      )}
    </>
  );
}

function Row({ version }: { version: QueueData["items"][number] }) {
  const { page } = useWorkspace();
  const [open, setOpen] = useState(false);
  const total = version.steps.reduce((sum, step) => sum + (step.duration_ms ?? 0), 0);
  return (
    <li className="border-b">
      <div className="flex flex-wrap items-center gap-x-5 gap-y-2 py-3">
        <KindIcon kind={version.kind} className="h-8 w-7" />
        <div className="min-w-0 flex-1 basis-52">
          <Link href={`${page}/documents/${version.document_id}`} className="block truncate underline-offset-4 hover:underline">
            {version.title}
          </Link>
          <p className="text-[11px] text-muted">
            Version {version.number}, {formatDate(version.created_at)}
          </p>
        </div>
        <StepStrip steps={version.steps} />
        <span className="w-28 text-xs">
          <StatusText status={version.status} />
        </span>
        <span className="figures w-16 text-right text-xs text-muted">{isWorking(version.status) ? "" : milliseconds(total)}</span>
        <Button size="sm" variant="quiet" aria-expanded={open} onClick={() => setOpen(!open)}>
          {open ? "Hide steps" : "Steps"}
        </Button>
      </div>
      {version.error && <ProcessingError version={version} />}
      {open && <Steps steps={version.steps} />}
    </li>
  );
}

export function ProcessingError({ version }: { version: DetailedVersion }) {
  const { api: path, canEdit } = useWorkspace();
  async function retry() {
    try {
      await api.post(`${path}/versions/${version.id}/retry`);
      await refresh(path);
    } catch (problem) {
      toast.error((problem as Error).message);
    }
  }
  return (
    <div className="mb-3 flex flex-wrap items-center justify-between gap-3 border-l-2 border-critical pl-3 text-xs">
      <p>{version.error}</p>
      {canEdit && (
        <Button size="sm" onClick={retry}>
          Try again
        </Button>
      )}
    </div>
  );
}

function describe(detail: Step["detail"]): string {
  return Object.entries(detail)
    .filter(([name, value]) => name !== "sha256" && value !== null)
    .map(([name, value]) => `${label(name).toLowerCase()} ${Array.isArray(value) ? value.join(", ") : value}`)
    .join(" · ");
}

export function Steps({ steps }: { steps: Step[] }) {
  return (
    <ol className="mb-4 space-y-1 border-l pl-4 text-xs">
      {steps.map((step) => (
        <li key={step.name} className={cn("flex flex-wrap gap-x-4", step.status === "skipped" && "text-muted")}>
          <span className="w-24">{step.name === "ocr" ? "OCR" : label(step.name)}</span>
          <span className="w-20">{step.status === "skipped" ? "Not needed" : label(step.status)}</span>
          <span className="figures w-16 text-right">{step.status === "skipped" ? "" : milliseconds(step.duration_ms)}</span>
          <span className="min-w-0 flex-1 basis-60 break-words text-muted">
            {step.error || describe(step.detail)}
            {step.attempts > 1 && ` (${plural(step.attempts, "attempt")})`}
          </span>
        </li>
      ))}
    </ol>
  );
}
