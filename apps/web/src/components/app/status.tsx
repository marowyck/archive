import type { VersionStatus } from "@/lib/types";
import { cn, label } from "@/lib/utils";

export function StatusText({ status }: { status: VersionStatus }) {
  return (
    <span className="inline-flex items-center gap-2 whitespace-nowrap">
      <span aria-hidden className={cn("size-1.5 rounded-full", status === "completed" ? "bg-mint" : status === "failed" ? "bg-critical" : "pulse-line bg-lavender")} />
      {status === "completed" ? "Indexed" : label(status)}
    </span>
  );
}
