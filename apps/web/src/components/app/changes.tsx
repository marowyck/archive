"use client";

import { useApi } from "@/lib/api";
import type { Comparison, DetailedVersion } from "@/lib/types";
import { cn, formatNumber, plural } from "@/lib/utils";
import { useWorkspace } from "@/lib/workspace";
import { Field, Select } from "../ui/field";
import { Failure, Loading, Stat, StatRow } from "../ui/panel";

const MARKS = { same: " ", changed: "~", added: "+", removed: "-" };
const NAMES = { same: "Unchanged", changed: "Changed", added: "Added", removed: "Removed" };

/** What is different between an earlier version and the one on the screen. */
export function Changes({ version, versions, from, onFrom }: { version: DetailedVersion; versions: DetailedVersion[]; from: string | null; onFrom: (id: string) => void }) {
  const { api: path } = useWorkspace();
  const others = versions.filter((v) => v.id !== version.id && v.status === "completed");
  const before = others.find((v) => v.id === from) ?? others.find((v) => v.number < version.number) ?? others[0];
  const { data, error } = useApi<Comparison>(`${path}/versions/${before.id}/compare/${version.id}`);
  return (
    <div>
      <div className="mb-5 max-w-60">
        <Field label={`Compare version ${version.number} with`}>
          {(props) => (
            <Select value={before.id} onChange={(e) => onFrom(e.target.value)} {...props}>
              {others.map((v) => (
                <option key={v.id} value={v.id}>
                  Version {v.number}
                </option>
              ))}
            </Select>
          )}
        </Field>
      </div>
      {error && <Failure message={error.message} />}
      {!data && !error && <Loading />}
      {data && (
        <>
          <StatRow className="mb-3 grid-cols-3">
            <Stat label="Changed" value={formatNumber(data.counts.changed)} />
            <Stat label="Added" value={formatNumber(data.counts.added)} />
            <Stat label="Removed" value={formatNumber(data.counts.removed)} />
          </StatRow>
          <p className="mb-6 text-xs text-muted">
            {data.passages.unchanged === 0
              ? `Every passage changed, so ${plural(data.passages.total, "new vector was", "new vectors were")} made.`
              : `${formatNumber(data.passages.unchanged)} of ${plural(data.passages.total, "passage")} did not change and kept ${data.passages.unchanged === 1 ? "its vector" : "their vectors"}.`}
            {data.citations > 0 && ` ${plural(data.citations, "answer quotes", "answers quote")} version ${data.before.number}.`}
          </p>
          {data.counts.changed + data.counts.added + data.counts.removed === 0 && <p>The text is the same in both versions.</p>}
          <ol className="border-y">
            {data.changes.map((change, i) =>
              change.kind === "skipped" ? (
                <li key={i} className="border-y border-dashed py-1.5 text-center text-[11px] text-muted">
                  {plural(change.count, "paragraph")} without changes
                </li>
              ) : (
                <li key={i} className={cn("grid grid-cols-[1.5rem_minmax(0,1fr)] py-2", change.kind === "same" && "text-muted")}>
                  <span className="dot text-lg leading-6">
                    <span aria-hidden>{MARKS[change.kind]}</span>
                    <span className="sr-only">{NAMES[change.kind]}</span>
                  </span>
                  <p className={cn("reading whitespace-pre-line break-words text-base", change.kind === "removed" && "text-muted line-through decoration-critical", change.kind === "added" && "underline decoration-mint decoration-2 underline-offset-4")}>
                    {change.kind === "changed"
                      ? change.parts.map(([kind, text], j) =>
                          kind === "removed" ? (
                            <del key={j} className="text-muted decoration-critical">
                              {text}
                            </del>
                          ) : kind === "added" ? (
                            <ins key={j} className="decoration-mint decoration-2 underline-offset-4">
                              {text}
                            </ins>
                          ) : (
                            <span key={j}>{text}</span>
                          ),
                        )
                      : change.text}
                  </p>
                </li>
              ),
            )}
          </ol>
        </>
      )}
    </div>
  );
}
