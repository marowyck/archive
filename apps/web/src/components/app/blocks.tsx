import { useEffect, useRef } from "react";
import { overlap, place, type Span } from "@/lib/documents";
import type { Block, Kind } from "@/lib/types";
import { cn } from "@/lib/utils";

const HEADING = ["", "text-3xl mt-10", "text-2xl mt-8", "text-xl mt-6", "text-lg mt-5", "text-lg mt-4", "text-lg mt-4"];

/** The text as Archive read it, with the cited part marked. */
export function Blocks({ blocks, kind, span }: { blocks: Block[]; kind: Kind; span: Span | null }) {
  return (
    <div className="reading mx-auto max-w-[44rem]">
      {blocks.map((block, i) => {
        const where = place(block, kind);
        const moved = where && where !== (blocks[i - 1] && place(blocks[i - 1], kind));
        return (
          <div key={block.id} className="relative">
            {moved && <p className="tag mb-2 mt-6 border-b pb-1 font-mono text-muted first:mt-0">{where}</p>}
            <BlockView block={block} part={overlap(block, span)} />
          </div>
        );
      })}
    </div>
  );
}

function BlockView({ block, part }: { block: Block; part: Span | null }) {
  const text = <Marked text={block.text} part={part} />;
  switch (block.kind) {
    case "heading":
      return <h2 className={cn("mb-3 font-medium leading-snug", HEADING[block.level] ?? HEADING[6])}>{text}</h2>;
    case "table":
      return block.rows ? <TableView rows={block.rows} marked={part !== null} /> : <p className="my-3">{text}</p>;
    case "code":
      return <pre className="my-4 overflow-x-auto border bg-panel p-4 font-mono text-xs leading-relaxed">{text}</pre>;
    case "quote":
      return <blockquote className="my-4 border-l-2 border-edge pl-4 italic">{text}</blockquote>;
    case "list_item":
      return <p className="my-1.5 pl-6 -indent-4">{text}</p>;
    case "reference":
      return <p className="my-2 pl-6 -indent-6 text-base text-muted">{text}</p>;
    default:
      return <p className="my-4 whitespace-pre-line">{text}</p>;
  }
}

/** Scrolls into view when it appears, so a citation opens at its own place. */
export function useReveal<T extends HTMLElement>(active: boolean) {
  const element = useRef<T>(null);
  useEffect(() => {
    if (active) element.current?.scrollIntoView({ block: "center" });
  }, [active]);
  return element;
}

function Marked({ text, part }: { text: string; part: Span | null }) {
  const element = useReveal<HTMLElement>(part !== null);
  if (!part) return text;
  return (
    <>
      {text.slice(0, part.start)}
      <mark ref={element} className="bg-apricot/25 text-ink underline decoration-apricot decoration-2 underline-offset-4">
        {text.slice(part.start, part.end)}
      </mark>
      {text.slice(part.end)}
    </>
  );
}

function TableView({ rows, marked }: { rows: string[][]; marked: boolean }) {
  const element = useReveal<HTMLDivElement>(marked);
  return (
    <div ref={element} role="region" aria-label="Table" tabIndex={0} className={cn("my-5 overflow-x-auto border", marked && "border-apricot")}>
      <table className="w-full border-collapse font-mono text-xs">
        <thead>
          <tr>
            {rows[0].map((cell, i) => (
              <th key={i} scope="col" className="border-b bg-panel px-3 py-2 text-left font-medium">
                {cell}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.slice(1).map((row, i) => (
            <tr key={i} className="border-t">
              {row.map((cell, j) => (
                <td key={j} className="px-3 py-1.5">
                  {cell}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
