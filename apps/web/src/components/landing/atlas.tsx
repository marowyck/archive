"use client";

import { useState } from "react";
import { cn, formatNumber } from "@/lib/utils";
import { milliseconds } from "@/lib/documents";
import { answered, type Asked, landing } from "./data";

const { books, passages } = landing;
const dots = books.map((_, book) => passages.filter((p) => p[2] === book).map(([x, y]) => `M${x} ${y}h0`).join(""));
const RULER = Array.from({ length: 21 }, (_, i) => i * 50);

/** Every passage of six books, placed by meaning, and how three questions found their answer. */
export function Atlas() {
  const [chosen, setChosen] = useState(0);
  const [book, setBook] = useState<number>();
  const asked = answered[chosen];
  return (
    <div className="grid border lg:grid-cols-[minmax(0,1.55fr)_minmax(0,1fr)]">
      <figure className="relative min-w-0 border-b lg:border-b-0 lg:border-r">
        <Picture asked={asked} book={book} />
        <figcaption className="border-t px-4 py-3 text-[11px] text-muted">
          Each dot is one of {formatNumber(passages.length)} passages, and similar ones are near each other. Lines lead to what the search found: <span className="text-apricot">cited</span>, better placed by <span className="text-sky">words</span>, or by{" "}
          <span className="text-ink">meaning</span>.
        </figcaption>
      </figure>
      <div className="flex min-w-0 flex-col">
        <div role="group" aria-label="Questions" className="border-b">
          {answered.map((q, i) => (
            <button
              key={q.question}
              type="button"
              aria-pressed={i === chosen}
              onClick={() => setChosen(i)}
              className={cn("flex w-full gap-3 border-b px-4 py-3 text-left last:border-0", i === chosen ? "bg-raised text-ink" : "text-muted hover:text-ink")}
            >
              <span aria-hidden className={cn("mt-1.5 size-2 shrink-0 rounded-full border", i === chosen ? "border-lavender bg-lavender" : "border-edge")} />
              {q.question}
            </button>
          ))}
        </div>
        <Reply key={chosen} asked={asked} />
        <ul className="mt-auto border-t py-2 text-[11px]" onPointerLeave={() => setBook(undefined)}>
          {books.map((b, i) => (
            <li key={b.title}>
              <button
                type="button"
                aria-pressed={book === i}
                onPointerEnter={() => setBook(i)}
                onFocus={() => setBook(i)}
                onBlur={() => setBook(undefined)}
                onClick={() => setBook(i)}
                className={cn("grid w-full grid-cols-[2.6rem_minmax(0,1fr)] px-4 py-1 text-left", book === i ? "text-ink" : "text-muted")}
              >
                <span className="figures">{b.year}</span>
                <span className="truncate">{b.title}</span>
              </button>
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
}

function Picture({ asked, book }: { asked: Asked; book?: number }) {
  const [x, y] = asked.place;
  return (
    <svg viewBox="-34 -34 1068 1068" className="block aspect-square w-full lg:aspect-auto lg:h-full lg:max-h-[52rem]" role="img" aria-label={`A map of ${passages.length} passages. The question reaches ${asked.hits.length} of them.`}>
      <g className="stroke-edge" strokeWidth="1">
        {RULER.map((at) => (
          <path key={at} d={`M${at} -20v${at % 250 ? 7 : 14}M${at} 1020v${at % 250 ? -7 : -14}M-20 ${at}h${at % 250 ? 7 : 14}M1020 ${at}h${at % 250 ? -7 : -14}`} />
        ))}
      </g>
      {dots.map((path, i) => (
        <path
          key={i}
          d={path}
          fill="none"
          strokeLinecap="round"
          strokeWidth={book === i ? 7 : 5}
          className={cn("transition-[stroke-opacity] duration-300", book === i ? "stroke-ink" : "stroke-lavender")}
          strokeOpacity={book === undefined ? 0.36 + (i % 3) * 0.14 : book === i ? 0.95 : 0.12}
        />
      ))}
      <g key={asked.question} className="develop">
        {asked.hits.map((hit) => {
          const [hx, hy] = passages[hit.passage];
          const strong = hit.cited;
          const byWords = (hit.keyword ?? Infinity) < (hit.semantic ?? Infinity);
          return (
            <g key={hit.passage} className={strong ? "stroke-apricot" : byWords ? "stroke-sky" : "stroke-ink"}>
              <path d={`M${x} ${y}Q${(x + hx) / 2 + (hy - y) * 0.18} ${(y + hy) / 2 - (hx - x) * 0.18} ${hx} ${hy}`} fill="none" strokeWidth={strong ? 3 : 1.4} className={strong ? "flow" : undefined} opacity={strong ? 1 : 0.7} />
              <circle cx={hx} cy={hy} r={strong ? 13 : 8} strokeWidth={strong ? 3 : 1.6} fill="var(--color-ground)" />
              {strong && <circle cx={hx} cy={hy} r="4" className="fill-apricot" stroke="none" />}
            </g>
          );
        })}
        <g className="stroke-ink" fill="none" strokeWidth="1.600">
          <circle cx={x} cy={y} r="22" fill="var(--color-ground)" />
          <circle cx={x} cy={y} r="34" strokeDasharray="2 6" />
          <path d={`M${x - 46} ${y}h24M${x + 22} ${y}h24M${x} ${y - 46}v24M${x} ${y + 22}v24`} />
          <circle cx={x} cy={y} r="6" className="fill-ink" stroke="none" />
        </g>
      </g>
    </svg>
  );
}

function Reply({ asked }: { asked: Asked }) {
  const citation = asked.citations[0];
  const source = books[citation.book];
  return (
    <div aria-live="polite" className="develop p-4 sm:p-6">
      <p className="reading text-xl leading-snug">
        {asked.statements.map((s) => (
          <span key={s.text} className={s.citations.length ? undefined : "text-muted"}>
            {s.text}
            {s.citations.length === 0 && <span className="font-mono text-[11px]"> (no source)</span>}
            {s.citations.map((n) => (
              <sup key={n} className="ml-0.5 font-mono text-xs text-apricot">
                {n}
              </sup>
            ))}{" "}
          </span>
        ))}
      </p>
      <blockquote className="mt-6 border-l-2 border-apricot pl-4">
        <p className="reading text-[15px] leading-relaxed text-muted">
          …{tail(citation.before)}
          <mark className="bg-apricot/15 px-0.5 text-ink">{citation.quote}</mark>
          {head(citation.after)}…
        </p>
        <footer className="mt-2 text-[11px] text-muted">
          {source.author}, {source.title}, {source.year}
          {citation.page && `, page ${citation.page}`}
        </footer>
      </blockquote>
      <p className="mt-5 text-[11px] text-muted">
        Found in {milliseconds(asked.search_ms)}. Written by {asked.model} on a home computer in {milliseconds(asked.ms)}.
      </p>
    </div>
  );
}

const tail = (text: string) => text.slice(-120).replace(/^\S*\s/, "");
const head = (text: string) => text.slice(0, 120).replace(/\s\S*$/, "");
