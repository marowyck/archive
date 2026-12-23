import { milliseconds } from "@/lib/documents";
import { formatNumber, label } from "@/lib/utils";
import type { Kind } from "@/lib/types";
import { KindIcon } from "../micro/kind-icon";
import { landing } from "./data";

const FORMATS: [Kind, string, string][] = [
  ["pdf", "PDF", "page and line"],
  ["image", "Scan", "page and line"],
  ["docx", "Word", "section"],
  ["pptx", "PowerPoint", "slide"],
  ["xlsx", "Excel", "sheet and rows"],
  ["csv", "CSV", "rows"],
  ["html", "Web page", "section"],
  ["md", "Markdown", "section"],
  ["txt", "Text", "section"],
];

/** The nine steps of a real book, and the book itself cut into passages. */
export function Ingest() {
  const book = landing.books[landing.tape_book];
  const steps = book.steps.filter((s) => s.status === "done");
  const total = steps.reduce((sum, s) => sum + (s.ms ?? 0), 0);
  return (
    <div className="border">
      <Tape />
      <div className="grid border-t lg:grid-cols-[1fr_1.3fr]">
        <div className="border-b p-5 sm:p-7 lg:border-b-0 lg:border-r">
          <p className="reading text-xl leading-snug">{book.title}</p>
          <p className="mt-1 text-muted">
            {book.author}, {book.year}. {formatNumber(book.words)} words became {landing.tape.length} passages in {milliseconds(total)}.
          </p>
          <dl className="mt-6 grid grid-cols-[1fr_auto] gap-y-1.5 text-xs">
            {steps.map((s) => (
              <div key={s.name} className="contents">
                <dt className="flex items-center gap-2.5">
                  <span aria-hidden className="size-2 bg-mint" />
                  {label(s.name)}
                </dt>
                <dd className="figures text-right text-muted">{milliseconds(s.ms)}</dd>
              </div>
            ))}
          </dl>
        </div>
        <div className="p-5 sm:p-7">
          <p className="mb-5 max-w-lg text-muted">Archive reports the place that each format has. A Word file has no fixed pages, so it never shows one.</p>
          <ul className="grid gap-px bg-line sm:grid-cols-3">
            {FORMATS.map(([kind, name, place]) => (
              <li key={kind} className="flex items-center gap-3 bg-ground p-3">
                <KindIcon kind={kind} className="h-8 w-7 shrink-0" />
                <span>
                  {name}
                  <span className="block text-[11px] text-muted">{place}</span>
                </span>
              </li>
            ))}
          </ul>
        </div>
      </div>
    </div>
  );
}

function Tape() {
  const { tape, books, tape_book } = landing;
  const length = books[tape_book].characters;
  const at = (n: number) => (n / length) * 1400;
  return (
    <svg viewBox="0 0 1400 96" preserveAspectRatio="none" className="block h-20 w-full sm:h-28" role="img" aria-label={`The book as a tape, cut into ${tape.length} passages`}>
      {Array.from({ length: 140 }, (_, i) => (
        <rect key={i} x={i * 10 + 3} y="6" width="3.500" height="5" className="fill-line" />
      ))}
      {tape.map(([start, end], i) => (
        <rect key={start} x={at(start)} y={i % 2 ? 54 : 22} width={Math.max(1, at(end) - at(start) - 0.6)} height="26" className="fill-lavender" opacity={0.45 + ((i * 7) % 5) * 0.11} />
      ))}
      {Array.from({ length: 140 }, (_, i) => (
        <rect key={i} x={i * 10 + 3} y="86" width="3.500" height="5" className="fill-line" />
      ))}
    </svg>
  );
}
