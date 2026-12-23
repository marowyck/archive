export type Role = "viewer" | "editor" | "owner";
export type Color = "lavender" | "apricot" | "mint" | "sky";
export type MarkName = "orbit" | "strata" | "lattice" | "lens" | "spiral" | "beacon";

export interface User {
  id: string;
  name: string;
  email: string;
  csrf_token: string;
}

export interface Workspace {
  id: string;
  name: string;
  description: string;
  color: Color;
  mark: MarkName;
  created_at: string;
  role: Role;
}

export interface Member {
  user_id: string;
  name: string;
  email: string;
  role: Role;
}

export interface Invitation {
  id: string;
  role: Role;
  created_at: string;
  expires_at: string;
}

export type Kind = "pdf" | "docx" | "pptx" | "xlsx" | "csv" | "txt" | "md" | "html" | "image" | "";
export type VersionStatus = "uploaded" | "queued" | "processing" | "extracting" | "chunking" | "embedding" | "indexing" | "completed" | "failed";

export interface Step {
  name: string;
  status: "running" | "done" | "skipped" | "failed";
  attempts: number;
  started_at: string;
  duration_ms: number | null;
  error: string;
  detail: Record<string, unknown>;
}

export interface Version {
  id: string;
  document_id: string;
  number: number;
  status: VersionStatus;
  error: string;
  digest: string | null;
  size: number;
  filename: string;
  kind: Kind;
  pages: number | null;
  words: number;
  language: string;
  details: Record<string, string | string[]>;
  warnings: string[];
  engine: string;
  created_at: string;
  updated_at: string;
  finished_at: string | null;
}

export interface DetailedVersion extends Version {
  steps: Step[];
}

export interface Document {
  id: string;
  source: "upload" | "web" | "note";
  kind: Kind;
  title: string;
  author: string;
  category: string;
  tags: string[];
  published: string;
  url: string | null;
  created_at: string;
  updated_at: string;
  current_id: string | null;
  latest: Version | null;
}

export interface DetailedDocument extends Document {
  versions: DetailedVersion[];
  collections: { id: string; name: string }[];
}

export interface PlacedLine {
  start: number;
  end: number;
  page: number;
  box: [number, number, number, number];
}

export interface Block {
  id: number;
  position: number;
  kind: "heading" | "paragraph" | "list_item" | "table" | "code" | "quote" | "reference";
  level: number;
  text: string;
  page: number | null;
  location: string;
  section: string[];
  rows: string[][] | null;
  lines: PlacedLine[];
  start: number;
  end: number;
}

export interface Collection {
  id: string;
  parent_id: string | null;
  name: string;
  description: string;
  documents: number;
}

export interface Page<T> {
  total: number;
  items: T[];
}

export interface Facet {
  value: string;
  count: number;
}

export interface Facets {
  tags: Facet[];
  kinds: Facet[];
  categories: Facet[];
  authors: Facet[];
}
