"use client";

import { Search } from "lucide-react";
import Link from "next/link";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import useSWR from "swr";
import { type ApiError, api, query, useApi } from "@/lib/api";
import { flatten, KIND_NAMES, milliseconds, passagePlace } from "@/lib/documents";
import type { Collection, Facets, Hit, Kind, SearchMode, SearchResult } from "@/lib/types";
import { cn, label, plural } from "@/lib/utils";
import { useWorkspace } from "@/lib/workspace";
import { FusionGraph } from "../micro/fusion-graph";
import { KindIcon } from "../micro/kind-icon";
import { Button } from "../ui/button";
import { Input, Select } from "../ui/field";
import { Empty, Failure, Loading, PageHeader } from "../ui/panel";

const NAMES = ["q", "mode", "kind", "collection", "tag", "since", "until"] as const;
const MODES: [SearchMode, string][] = [
  ["hybrid", "Both"],
  ["semantic", "Meaning"],
  ["keyword", "Words"],
];

export function SearchPage() {
  const { api: path } = useWorkspace();
  const params = useSearchParams();
  const router = useRouter();
  const pathname = usePathname();
  const input = useRef<HTMLInputElement>(null);
  const values = Object.fromEntries(NAMES.map((name) => [name, params.get(name) ?? ""])) as Record<(typeof NAMES)[number], string>;
  const mode = (values.mode || "hybrid") as SearchMode;
  const set = (changes: Record<string, string>) => router.replace(pathname + query({ ...values, ...changes }), { scroll: false });

  const { data, error, isLoading, mutate } = useSWR<SearchResult, ApiError>(
    values.q ? ["search", path, JSON.stringify(values)] : null,
    () =>
      api.post<SearchResult>(`${path}/search`, {
        query: values.q,
        mode,
        filters: {
          kinds: values.kind ? [values.kind] : [],
          collections: values.collection ? [values.collection] : [],
          tags: values.tag ? [values.tag] : [],
          since: values.since,
          until: values.until,
        },
      }),
    { revalidateOnFocus: false, shouldRetryOnError: false, keepPreviousData: true },
  );

  useEffect(() => input.current?.focus(), []);

  return (
    <>
      <PageHeader title="Search" />
      <form
        role="search"
        onSubmit={(event) => {
          event.preventDefault();
          set({ q: String(new FormData(event.currentTarget).get("q")).trim() });
        }}
        className="flex items-center gap-3 border-b-2 border-edge pb-2 focus-within:border-lavender"
      >
        <Search aria-hidden className="size-5 shrink-0 text-muted" />
        <input
          ref={input}
          key={values.q}
          name="q"
          type="search"
          aria-label="Search the workspace"
          placeholder="Words, a question, or “an exact phrase”"
          defaultValue={values.q}
          maxLength={1000}
          className="reading min-w-0 flex-1 bg-transparent text-xl placeholder:text-muted focus:outline-none sm:text-2xl"
        />
        <Button type="submit" variant="primary">
          Search
        </Button>
      </form>
      <Filters values={values} mode={mode} set={set} />
      {error && <Failure message={error.message} onRetry={() => mutate()} />}
      {isLoading && !data && <Loading />}
      {!values.q && (
        <Empty title="Search inside every document">
          <p>Archive looks for the meaning of what you write and for its words, then joins both. Put a phrase in quotes to find it exactly, or a minus before a word to leave it out.</p>
        </Empty>
      )}
      {values.q && data && !error && <Results key={data.id} result={data} mode={mode} />}
    </>
  );
}

function Filters({ values, mode, set }: { values: Record<(typeof NAMES)[number], string>; mode: SearchMode; set: (changes: Record<string, string>) => void }) {
  const { api: path } = useWorkspace();
  const facets = useApi<Facets>(`${path}/facets`).data;
  const collections = useApi<Collection[]>(`${path}/collections`).data;
  return (
    <div className="my-4 flex flex-wrap items-center gap-2">
      <div role="group" aria-label="Search by" className="flex rounded-md border">
        {MODES.map(([value, text]) => (
          <button
            key={value}
            type="button"
            aria-pressed={mode === value}
            onClick={() => set({ mode: value === "hybrid" ? "" : value })}
            className={cn("h-9 px-3 text-xs first:rounded-l-md last:rounded-r-md", mode === value ? "bg-raised text-ink" : "text-muted hover:text-ink")}
          >
            {text}
          </button>
        ))}
      </div>
      {facets && facets.kinds.length > 1 && (
        <Select aria-label="Format" value={values.kind} onChange={(e) => set({ kind: e.target.value })} className="w-auto">
          <option value="">All formats</option>
          {facets.kinds.map(({ value }) => (
            <option key={value} value={value}>
              {KIND_NAMES[value as Kind]}
            </option>
          ))}
        </Select>
      )}
      {collections && collections.length > 0 && (
        <Select aria-label="Collection" value={values.collection} onChange={(e) => set({ collection: e.target.value })} className="w-auto max-w-52">
          <option value="">All collections</option>
          {flatten(collections).map((c) => (
            <option key={c.id} value={c.id}>
              {"\u2003".repeat(c.depth) + c.name}
            </option>
          ))}
        </Select>
      )}
      {facets && facets.tags.length > 0 && (
        <Select aria-label="Tag" value={values.tag} onChange={(e) => set({ tag: e.target.value })} className="w-auto max-w-44">
          <option value="">All tags</option>
          {facets.tags.map(({ value }) => (
            <option key={value}>{value}</option>
          ))}
        </Select>
      )}
      <label className="flex items-center gap-2 text-xs text-muted">
        Published from
        <Input type="date" value={values.since} onChange={(e) => set({ since: e.target.value })} className="w-auto" />
      </label>
      <label className="flex items-center gap-2 text-xs text-muted">
        to
        <Input type="date" value={values.until} onChange={(e) => set({ until: e.target.value })} className="w-auto" />
      </label>
    </div>
  );
}

function Results({ result, mode }: { result: SearchResult; mode: SearchMode }) {
  const [explaining, setExplaining] = useState(false);
  const [active, setActive] = useState<number>();
  const { items } = result;
  const documents = new Set(items.map((hit) => hit.document.id)).size;
  return (
    <>
      {result.warnings.map((warning) => (
        <p key={warning} role="status" className="mb-4 border-l-2 border-apricot pl-3 text-xs">
          {warning}
        </p>
      ))}
      {items.length === 0 ? (
        <Empty title="Nothing found">
          <p>Try other words, or remove a filter.</p>
        </Empty>
      ) : (
        <div className={cn("grid grid-cols-1 gap-8", explaining && "xl:grid-cols-[minmax(0,1fr)_24rem]")}>
          <div className="min-w-0">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b py-2 text-xs text-muted">
              <p role="status">
                {plural(items.length, "passage")} in {plural(documents, "document")}, {milliseconds(result.timings.total)}
              </p>
              <Button size="sm" variant="quiet" aria-expanded={explaining} onClick={() => setExplaining(!explaining)}>
                {explaining ? "Hide explanation" : "Explain this ranking"}
              </Button>
            </div>
            <ol className="divide-y">
              {items.map((hit, i) => (
                <li key={hit.id} onMouseEnter={() => setActive(i)} onMouseLeave={() => setActive(undefined)}>
                  <Result hit={hit} />
                </li>
              ))}
            </ol>
          </div>
          {explaining && <Explanation result={result} mode={mode} active={active} />}
        </div>
      )}
    </>
  );
}

function Result({ hit }: { hit: Hit }) {
  const { page } = useWorkspace();
  const where = [passagePlace(hit, hit.document.kind), ...hit.section].filter(Boolean).join(" / ");
  return (
    <Link href={`${page}/documents/${hit.document.id}${query({ version: hit.version_id, at: `${hit.start}-${hit.end}` })}`} className="group flex gap-4 py-5">
      <KindIcon kind={hit.document.kind} className="mt-0.5 h-9 w-8" />
      <div className="min-w-0 flex-1">
        <p className="underline-offset-4 group-hover:underline">{hit.document.title}</p>
        <p className="mb-2 text-[11px] text-muted">{where}</p>
        {hit.context && <p className="text-xs text-muted">{hit.context}</p>}
        <p className="reading line-clamp-5 whitespace-pre-line break-words text-base leading-relaxed text-ink/90">
          <Highlighted text={hit.text} ranges={hit.highlights} />
        </p>
      </div>
      <dl className="hidden w-24 shrink-0 text-right text-[11px] text-muted sm:block">
        <div>
          <dt className="inline">Meaning </dt>
          <dd className="figures inline text-lavender">{hit.semantic ? `#${hit.semantic.rank}` : "n/a"}</dd>
        </div>
        {hit.rerank !== null && (
          <div>
            <dt className="inline">Reread </dt>
            <dd className="figures inline text-ink">{hit.rerank.toFixed(2)}</dd>
          </div>
        )}
        <div>
          <dt className="inline">Words </dt>
          <dd className="figures inline text-sky">{hit.keyword ? `#${hit.keyword.rank}` : "n/a"}</dd>
        </div>
      </dl>
    </Link>
  );
}

export function Highlighted({ text, ranges }: { text: string; ranges: [number, number][] }) {
  const parts: React.ReactNode[] = [];
  let position = 0;
  for (const [start, end] of ranges) {
    parts.push(text.slice(position, start));
    parts.push(
      <mark key={start} className="bg-transparent text-ink underline decoration-sky decoration-2 underline-offset-4">
        {text.slice(start, end)}
      </mark>,
    );
    position = end;
  }
  return (
    <>
      {parts}
      {text.slice(position)}
    </>
  );
}

/** What the search did: the same numbers that Archive keeps for each search. */
function Explanation({ result, mode, active }: { result: SearchResult; mode: SearchMode; active?: number }) {
  const heaviest = Math.max(...result.words.map((w) => w.weight), 0.01);
  return (
    <aside aria-label="Explanation" className="space-y-7 text-xs xl:border-l xl:pl-6">
      <section>
        <h2 className="tag mb-3">Two rankings, one result</h2>
        <FusionGraph hits={result.items} active={active} />
        <p className="mt-3 text-muted">
          {mode === "hybrid"
            ? "A passage near the top of both rankings goes first. Only positions are joined, because the two scores have different scales."
            : `Only the ranking by ${mode === "semantic" ? "meaning" : "words"} was used.`}
          {result.items.some((hit) => hit.rerank !== null) && " Then a second model read the first passages together with your question, and put them in its own order."}
        </p>
      </section>
      {result.words.length > 0 && mode !== "semantic" && (
        <section>
          <h2 className="tag mb-3">Weight of each word</h2>
          <dl className="space-y-1.5">
            {result.words.map((word) => (
              <div key={word.text} className="grid grid-cols-[7rem_1fr_2.5rem] items-center gap-2">
                <dt className="truncate">{word.text}</dt>
                <dd className="contents">
                  <span className="h-1.5 bg-raised">
                    <span className="block h-full bg-sky" style={{ width: `${(word.weight / heaviest) * 100}%` }} />
                  </span>
                  <span className="figures text-right text-muted">{word.weight.toFixed(1)}</span>
                </dd>
              </div>
            ))}
          </dl>
          <p className="mt-3 text-muted">Words that appear in few passages weigh more.</p>
        </section>
      )}
      <section>
        <h2 className="tag mb-3">Time</h2>
        <dl className="grid grid-cols-[1fr_auto] gap-y-1">
          {Object.entries(result.timings).map(([name, value]) => (
            <div key={name} className="contents">
              <dt className="text-muted">{label(name)}</dt>
              <dd className="figures text-right">{milliseconds(value)}</dd>
            </div>
          ))}
        </dl>
        <p className="mt-3 text-muted">
          Compared {plural(result.candidates.semantic, "passage")} by meaning and {result.candidates.keyword} by words.
        </p>
      </section>
    </aside>
  );
}
