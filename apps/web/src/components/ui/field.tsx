import { useId } from "react";
import { cn } from "@/lib/utils";

const control =
  "w-full rounded-md border border-edge bg-ground px-3 text-ink placeholder:text-muted/80 hover:border-muted focus:border-ink disabled:opacity-50";

export function Input({ className, ...props }: React.ComponentProps<"input">) {
  return <input className={cn(control, "h-9", className)} {...props} />;
}

export function Textarea({ className, ...props }: React.ComponentProps<"textarea">) {
  return <textarea className={cn(control, "min-h-20 py-2", className)} {...props} />;
}

export function Select({ className, ...props }: React.ComponentProps<"select">) {
  return <select className={cn(control, "h-9 pr-8", className)} {...props} />;
}

/** Label, control and hint, wired together for assistive technology. */
export function Field({
  label,
  hint,
  children,
}: {
  label: string;
  hint?: string;
  children: (props: { id: string; "aria-describedby"?: string }) => React.ReactNode;
}) {
  const id = useId();
  return (
    <div className="space-y-1.5">
      <label htmlFor={id} className="block text-xs">
        {label}
      </label>
      {children({ id, "aria-describedby": hint ? `${id}-hint` : undefined })}
      {hint && (
        <p id={`${id}-hint`} className="text-[11px] text-muted">
          {hint}
        </p>
      )}
    </div>
  );
}

export function Check({ label, ...props }: { label: React.ReactNode } & React.ComponentProps<"input">) {
  return (
    <label className="flex cursor-pointer items-center gap-2.5 text-xs">
      <input type="checkbox" className="size-3.5 shrink-0 accent-ink" {...props} />
      <span>{label}</span>
    </label>
  );
}

export function FormError({ message }: { message?: string }) {
  return message ? (
    <p role="alert" className="mb-4 border-l-2 border-critical pl-3 text-xs">
      {message}
    </p>
  ) : null;
}
