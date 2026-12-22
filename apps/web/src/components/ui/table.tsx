import { cn } from "@/lib/utils";

/** Wide tables scroll inside their own box, which keyboard users can focus. */
export function Table({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div role="region" aria-label={label} tabIndex={0} className="overflow-x-auto">
      <table className="w-full border-collapse text-xs [&_tbody_tr]:border-t">{children}</table>
    </div>
  );
}

export function Th({ children, right, className }: { children?: React.ReactNode; right?: boolean; className?: string }) {
  return (
    <th scope="col" className={cn("whitespace-nowrap px-4 py-2.5 font-normal text-muted", right ? "text-right" : "text-left", className)}>
      {children}
    </th>
  );
}

export function Td({ children, right, className }: { children?: React.ReactNode; right?: boolean; className?: string }) {
  return <td className={cn("px-4 py-2.5 align-top", right && "figures text-right", className)}>{children}</td>;
}
