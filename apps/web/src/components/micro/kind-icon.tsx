import { KIND_NAMES } from "@/lib/documents";
import type { Kind } from "@/lib/types";
import { cn } from "@/lib/utils";

const INSIDE: Record<Kind, React.ReactNode> = {
  pdf: <path d="M8 13h12M8 17h12M8 21h7" />,
  docx: <path d="M8 13h12M8 17h5M15 17h5M8 21h12" />,
  pptx: <path d="M8 13h12v8H8zM8 24h5" />,
  xlsx: <path d="M8 13h12v10H8zM8 18h12M14 13v10" />,
  csv: <path d="M9 13v10M14 13v10M19 13v10" strokeDasharray="2 2" />,
  txt: <path d="M8 13h12M8 17h9M8 21h11" strokeDasharray="4 1.500" />,
  md: <path d="M8 22v-8l3.500 4 3.500-4v8M19 14v8M17 20l2 2 2-2" />,
  html: <path d="M12 14l-4 4 4 4M16 14l4 4-4 4" />,
  image: <path d="M8 22l4-6 3 4 2-2 3 4zM17 13.500h1.500" />,
  "": <path d="M14 13v6M14 22v.5" />,
};

/** A sheet with a folded corner. What is on it says which format it is. */
export function KindIcon({ kind, className }: { kind: Kind; className?: string }) {
  return (
    <svg role="img" aria-label={KIND_NAMES[kind]} viewBox="0 0 28 32" fill="none" stroke="currentColor" strokeWidth="1.2" className={cn("shrink-0 text-lavender", className)}>
      <path d="M3.500 2.500h15l6 6v21h-21zM18.500 2.500v6h6" className="text-edge" stroke="currentColor" />
      {INSIDE[kind]}
    </svg>
  );
}
