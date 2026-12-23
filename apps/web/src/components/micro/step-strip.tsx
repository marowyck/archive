import { milliseconds } from "@/lib/documents";
import type { Step } from "@/lib/types";
import { cn, label } from "@/lib/utils";

export const STEP_NAMES = ["fetch", "store", "extract", "ocr", "normalize", "metadata", "chunk", "embed", "index"];

const STYLE: Record<Step["status"] | "waiting", string> = {
  done: "bg-mint",
  running: "bg-lavender pulse-line",
  failed: "bg-critical",
  skipped: "bg-edge/60",
  waiting: "border border-edge",
};

/** One cell per step of the pipeline, filled as the document moves along. */
export function StepStrip({ steps, className }: { steps: Step[]; className?: string }) {
  const byName = new Map(steps.map((step) => [step.name, step]));
  const done = steps.filter((s) => s.status === "done" || s.status === "skipped").length;
  return (
    <div role="img" aria-label={`${done} of ${STEP_NAMES.length} steps finished`} className={cn("flex gap-1", className)}>
      {STEP_NAMES.map((name) => {
        const step = byName.get(name);
        return <span key={name} title={`${label(name)}: ${step ? `${step.status}${step.duration_ms === null ? "" : `, ${milliseconds(step.duration_ms)}`}` : "waiting"}`} className={cn("h-3 w-4 rounded-[1px]", STYLE[step?.status ?? "waiting"])} />;
      })}
    </div>
  );
}
