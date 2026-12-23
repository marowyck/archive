"use client";

import useSWRInfinite from "swr/infinite";
import { api, query } from "@/lib/api";
import { passagePlace } from "@/lib/documents";
import type { Chunking, Page, Passage, Version } from "@/lib/types";
import { label, plural } from "@/lib/utils";
import { useWorkspace } from "@/lib/workspace";
import { PassageTape } from "../micro/passage-tape";
import { Button } from "../ui/button";
import { Failure, Loading } from "../ui/panel";

const BATCH = 200;
type Part = Page<Passage> & { chunking: Partial<Chunking> };

/** How a version was divided. This is what searches compare and what answers cite. */
export function Passages({ version }: { version: Version }) {
  const { api: path } = useWorkspace();
  const { data, error, size, setSize } = useSWRInfinite<Part, Error>(
    (index, previous: Part | null) =>
      previous && previous.items.length < BATCH ? null : `${path}/versions/${version.id}/chunks${query({ limit: BATCH, after: index === 0 ? -1 : previous?.items.at(-1)?.position })}`,
    api.get,
    { revalidateFirstPage: false, revalidateOnFocus: false },
  );
  if (error) return <Failure message={error.message} />;
  if (!data) return <Loading />;
  const passages = data.flatMap((part) => part.items);
  const { total, chunking } = data[0];
  const length = Math.max(1, passages.at(-1)?.end ?? 1);
  return (
    <div>
      <p className="mb-3 text-xs text-muted">
        {plural(total, "passage")}
        {chunking.strategy && `, ${label(chunking.strategy).toLowerCase()} strategy, up to ${chunking.size} tokens`}
      </p>
      <PassageTape passages={passages} length={length} onSelect={(id) => document.getElementById(`passage-${id}`)?.scrollIntoView({ block: "center" })} />
      <ol className="mt-6 divide-y border-y">
        {passages.map((p) => (
          <li key={p.id} id={`passage-${p.id}`} className="grid gap-x-6 gap-y-2 py-5 sm:grid-cols-[7rem_minmax(0,1fr)]">
            <div className="text-[11px] text-muted">
              <p className="dot text-2xl text-ink">{p.position + 1}</p>
              <p>{plural(p.tokens, "token")}</p>
              <p>{passagePlace(p, version.kind)}</p>
              {p.kind !== "text" && <p>{label(p.kind)}</p>}
            </div>
            <div className="min-w-0">
              {p.section.length > 0 && <p className="mb-1.5 text-[11px] text-muted">{p.section.join(" / ")}</p>}
              {p.context && <p className="mb-1 whitespace-pre-line text-xs text-sky">{p.context}</p>}
              <p className="reading whitespace-pre-line break-words text-base leading-relaxed">{p.text}</p>
            </div>
          </li>
        ))}
      </ol>
      {passages.length < total && (
        <Button className="mt-4" onClick={() => setSize(size + 1)}>
          Show more
        </Button>
      )}
    </div>
  );
}
