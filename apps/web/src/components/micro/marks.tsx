import type { Color, MarkName } from "@/lib/types";
import { cn } from "@/lib/utils";

type SvgProps = React.ComponentProps<"svg">;

/** An archway, with the one thing you were looking for inside. */
export function Logo({ className, ...props }: SvgProps) {
  return (
    <svg aria-hidden viewBox="0 0 32 32" fill="none" stroke="currentColor" strokeWidth="1.6" className={cn("text-lavender", className)} {...props}>
      <path d="M5 27V13a11 11 0 0 1 22 0v14M8 27V13.500a8 8 0 0 1 16 0V27M11 27V14a5 5 0 0 1 10 0v13M3 27h26" />
      <circle cx="16" cy="21" r="1.700" fill="var(--color-apricot)" stroke="none" />
    </svg>
  );
}

export const TEXT_COLOR: Record<Color, string> = {
  lavender: "text-lavender",
  apricot: "text-apricot",
  mint: "text-mint",
  sky: "text-sky",
};

const ring = (count: number, radius: number, size: number) =>
  Array.from({ length: count }, (_, i) => {
    const angle = (i / count) * Math.PI * 2;
    return <circle key={i} cx={(24 + Math.cos(angle) * radius).toFixed(2)} cy={(24 + Math.sin(angle) * radius).toFixed(2)} r={size} fill="currentColor" stroke="none" />;
  });

const MARKS: Record<MarkName, React.ReactNode> = {
  orbit: (
    <>
      <circle cx="24" cy="24" r="4" />
      <ellipse cx="24" cy="24" rx="20" ry="8" />
      <ellipse cx="24" cy="24" rx="20" ry="8" transform="rotate(60 24 24)" />
      <ellipse cx="24" cy="24" rx="20" ry="8" transform="rotate(120 24 24)" />
    </>
  ),
  strata: (
    <>
      {[10, 17, 24, 31, 38].map((y, i) => (
        <path key={y} d={`M4 ${y}c7-${6 - i} 13-${6 - i} 20 0s13 ${6 - i} 20 0`} />
      ))}
    </>
  ),
  lattice: (
    <>
      <path d="M24 4l17.300 10v20L24 44 6.700 34V14zM24 4v40M6.700 14l34.600 20M41.300 14L6.700 34" />
    </>
  ),
  lens: (
    <>
      <circle cx="18" cy="24" r="13" />
      <circle cx="30" cy="24" r="13" />
      <path d="M24 13v22" strokeDasharray="1.500 2.500" />
    </>
  ),
  spiral: <path d="M24 24c0-3 5-3 5 1s-9 6-11-1 7-14 14-10 8 18-3 21-22-6-19-19S27 1 37 8" />,
  beacon: (
    <>
      {ring(12, 19, 1.4)}
      {ring(8, 11, 1.1)}
      <path d="M24 20v8M20 24h8" />
    </>
  ),
};

export const MARK_NAMES = Object.keys(MARKS) as MarkName[];

export function WorkspaceMark({ mark, color, className }: { mark: MarkName; color: Color; className?: string }) {
  return (
    <svg aria-hidden viewBox="0 0 48 48" fill="none" stroke="currentColor" strokeWidth="1.25" className={cn("shrink-0", TEXT_COLOR[color], className)}>
      {MARKS[mark]}
    </svg>
  );
}

/** Nothing here yet: an empty catalogue drawer. */
export function EmptyDrawer({ className }: { className?: string }) {
  return (
    <svg aria-hidden viewBox="0 0 96 72" fill="none" stroke="currentColor" className={className}>
      <path d="M8 26h80v38H8zM8 26l10-14h60l10 14M38 42h20v8H38z" />
      <path d="M22 12v14M34 12v14M48 12v14M62 12v14M74 12v14" strokeDasharray="2 3" />
    </svg>
  );
}
