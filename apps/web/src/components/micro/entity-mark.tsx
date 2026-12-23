import { ENTITY_KINDS, type Shape } from "@/lib/graph";
import type { EntityKind } from "@/lib/types";
import { cn } from "@/lib/utils";

const SHAPES: Record<Shape, React.ReactNode> = {
  circle: <circle cx="8" cy="8" r="5" />,
  square: <path d="M3.5 3.5h9v9h-9z" />,
  triangle: <path d="M8 2.500l6 10.500H2z" />,
  diamond: <path d="M8 1.500 14.500 8 8 14.500 1.500 8z" />,
};

/** The same shape and colour as in the graph. */
export function EntityMark({ kind, className }: { kind: EntityKind; className?: string }) {
  const { name, shape, color } = ENTITY_KINDS[kind];
  return (
    <svg role="img" aria-label={name} viewBox="0 0 16 16" fill={color} className={cn("size-3 shrink-0", className)}>
      {SHAPES[shape]}
    </svg>
  );
}
