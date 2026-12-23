import { cn } from "@/lib/utils";
import type { Passage } from "@/lib/types";

const COLOR = { text: "bg-lavender/70", table: "bg-sky/80", reference: "bg-edge" };

/** The whole document as a tape, cut where its passages begin and end. */
export function PassageTape({ passages, length, onSelect }: { passages: Passage[]; length: number; onSelect: (id: number) => void }) {
  return (
    <div className="relative h-10 border-y bg-[repeating-linear-gradient(90deg,var(--color-line)_0_1px,transparent_1px_8px)]">
      {passages.map((p, i) => (
        <button
          key={p.id}
          type="button"
          tabIndex={-1}
          aria-hidden
          title={`Passage ${p.position + 1}, ${p.tokens} tokens`}
          onClick={() => onSelect(p.id)}
          className={cn("absolute h-3.5 rounded-[1px] hover:brightness-125", i % 2 ? "bottom-1" : "top-1", COLOR[p.kind])}
          style={{ left: `${(p.start / length) * 100}%`, width: `max(2px, ${((p.end - p.start) / length) * 100}%)` }}
        />
      ))}
    </div>
  );
}
