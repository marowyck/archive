import { cn } from "@/lib/utils";

const ROWS = 9;
const COLUMNS = 32;

/** Which holes are open. Fixed arithmetic, so server and browser draw the same card. */
const punched = (row: number, column: number) => (column * 7 + row * 13 + ((column * row) % 5) * 3) % 11 < 3;

/** A punched catalogue card: how libraries were searched before search. */
export function CatalogueCard({ className }: { className?: string }) {
  return (
    <svg aria-hidden viewBox="0 0 400 236" fill="none" stroke="currentColor" className={cn("text-edge", className)}>
      <path d="M22 .5h377v235H.5v-213z" fill="var(--color-panel)" />
      <path d="M20 40.500h360M20 62.500h230M20 78.500h170" />
      <path d="M20 26h96" stroke="var(--color-lavender)" strokeWidth="6" />
      <path d="M344 26h36" stroke="var(--color-apricot)" strokeWidth="6" />
      {Array.from({ length: ROWS * COLUMNS }, (_, i) => {
        const row = Math.floor(i / COLUMNS);
        const column = i % COLUMNS;
        const open = punched(row, column);
        return (
          <rect key={i} x={20 + column * 11.4} y={98 + row * 13.5} width="5" height="8.500" rx="1" stroke="none" fill={open ? "var(--color-lavender)" : "var(--color-line)"} opacity={open ? 0.9 : 0.7} />
        );
      })}
    </svg>
  );
}
