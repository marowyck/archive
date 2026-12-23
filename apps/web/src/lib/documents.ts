import type { Block, Collection, Kind, Passage, Version, VersionStatus } from "./types";

export const KIND_NAMES: Record<Kind, string> = {
  pdf: "PDF",
  docx: "Word",
  pptx: "Slides",
  xlsx: "Sheet",
  csv: "CSV",
  txt: "Text",
  md: "Markdown",
  html: "Web page",
  image: "Image",
  "": "File",
};

export const ACCEPT = ".pdf,.docx,.pptx,.xlsx,.csv,.txt,.md,.markdown,.html,.htm,.png,.jpg,.jpeg,.tif,.tiff,.webp";

export const isWorking = (status?: VersionStatus) => status !== undefined && status !== "completed" && status !== "failed";

/** A span of characters in the text of a version, as "120-180" in addresses. */
export interface Span {
  start: number;
  end: number;
}

export function parseSpan(value: string | null): Span | null {
  const match = /^(\d+)-(\d+)$/.exec(value ?? "");
  if (!match) return null;
  const span = { start: Number(match[1]), end: Number(match[2]) };
  return span.end > span.start ? span : null;
}

/** The part of a block inside a span, counted from the start of the block. */
export function overlap(block: Pick<Block, "start" | "end">, span: Span | null): Span | null {
  if (!span) return null;
  const start = Math.max(block.start, span.start);
  const end = Math.min(block.end, span.end);
  return end > start ? { start: start - block.start, end: end - block.start } : null;
}

/** Rectangles to paint over a page for a span of text. */
export function boxesOn(page: number, blocks: Block[], span: Span | null) {
  return blocks.flatMap((block) => {
    const part = overlap(block, span);
    if (!part) return [];
    return block.lines.filter((line) => line.page === page && line.end > part.start && line.start < part.end).map((line) => line.box);
  });
}

/** Where a block is, in the words of its own format. Never a made-up page. */
export function place(block: Pick<Block, "page" | "location">, kind: Kind): string {
  const unit = kind === "pptx" ? "slide" : "page";
  return [block.page ? `${unit} ${block.page}` : "", block.location].filter(Boolean).join(", ");
}

/** The same for a passage, which can cross pages. */
export function passagePlace(passage: Pick<Passage, "page" | "last_page" | "location">, kind: Kind): string {
  const { page, last_page: last } = passage;
  if (page && last && last !== page) return `${kind === "pptx" ? "slides" : "pages"} ${page} to ${last}`;
  return place(passage, kind);
}

export interface TreeNode extends Collection {
  depth: number;
}

/** Collections in the order of a tree, each one after its parent. */
export function flatten(collections: Collection[], parent: string | null = null, depth = 0): TreeNode[] {
  return collections.filter((c) => c.parent_id === parent).flatMap((c) => [{ ...c, depth }, ...flatten(collections, c.id, depth + 1)]);
}

export function fileSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 ** 2) return `${Math.round(bytes / 1024)} KB`;
  return `${(bytes / 1024 ** 2).toFixed(1)} MB`;
}

export function milliseconds(value: number | null): string {
  if (value === null) return "n/a";
  return value < 1000 ? `${value} ms` : `${(value / 1000).toFixed(1)} s`;
}

export function summary(version: Version, kind: Kind): string {
  const parts = [KIND_NAMES[version.kind || kind]];
  if (version.pages) parts.push(`${version.pages} ${kind === "pptx" ? "slide" : "page"}${version.pages === 1 ? "" : "s"}`);
  if (version.size) parts.push(fileSize(version.size));
  return parts.join(", ");
}
