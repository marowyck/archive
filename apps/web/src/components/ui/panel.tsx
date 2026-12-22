import { cn } from "@/lib/utils";
import { EmptyDrawer } from "../micro/marks";
import { Button } from "./button";

export function Panel({
  title,
  aside,
  children,
  className,
  flush,
}: {
  title?: string;
  aside?: React.ReactNode;
  children: React.ReactNode;
  className?: string;
  flush?: boolean;
}) {
  return (
    <section className={cn("min-w-0 rounded-md border bg-panel", className)}>
      {title && (
        <header className="flex min-h-11 flex-wrap items-center justify-between gap-x-4 gap-y-2 border-b px-4 py-2">
          <h2 className="tag text-xs">{title}</h2>
          {aside && <div className="text-xs text-muted">{aside}</div>}
        </header>
      )}
      <div className={flush ? undefined : "p-4"}>{children}</div>
    </section>
  );
}

export function PageHeader({
  title,
  description,
  children,
}: {
  title: string;
  description?: React.ReactNode;
  children?: React.ReactNode;
}) {
  return (
    <div className="mb-7 flex flex-wrap items-end justify-between gap-4">
      <div className="min-w-0">
        <h1 className="display break-words text-4xl sm:text-[3.1rem]">{title}</h1>
        {description && <div className="mt-2.5 text-muted">{description}</div>}
      </div>
      {children && <div className="flex flex-wrap gap-2">{children}</div>}
    </div>
  );
}

export function Stat({ label, value, note }: { label: string; value: React.ReactNode; note?: React.ReactNode }) {
  return (
    <div className="min-w-0 bg-panel p-4">
      <p className="tag text-muted">{label}</p>
      <p className="dot mt-2 text-[2.6rem] leading-none">{value}</p>
      {note && <p className="mt-2 text-[11px] text-muted">{note}</p>}
    </div>
  );
}

export function StatRow({ children, className }: { children: React.ReactNode; className?: string }) {
  return <div className={cn("grid gap-px border bg-line", className)}>{children}</div>;
}

export function Empty({ title, children }: { title: string; children?: React.ReactNode }) {
  return (
    <div className="flex flex-col items-center px-6 py-14 text-center">
      <EmptyDrawer className="mb-5 h-16 w-24 text-muted" />
      <p className="font-medium">{title}</p>
      {children && <div className="mt-2 max-w-md space-y-4 text-muted">{children}</div>}
    </div>
  );
}

export function Failure({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div role="alert" className="border border-critical/60 p-4">
      <p>{message}</p>
      {onRetry && (
        <Button size="sm" className="mt-3" onClick={onRetry}>
          Try again
        </Button>
      )}
    </div>
  );
}

export function Loading({ rows = 6, label = "Loading" }: { rows?: number; label?: string }) {
  return (
    <div role="status" aria-label={label} className="space-y-3 p-4">
      {Array.from({ length: rows }, (_, i) => (
        <div key={i} className="pulse-line h-4 bg-raised" style={{ width: `${92 - ((i * 17) % 45)}%` }} />
      ))}
    </div>
  );
}
