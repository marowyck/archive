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

export interface Passage {
  id: number;
  position: number;
  kind: "text" | "table" | "reference";
  text: string;
  context: string;
  section: string[];
  page: number | null;
  last_page: number | null;
  location: string;
  start: number;
  end: number;
  tokens: number;
}

export interface Hit extends Passage {
  version_id: string;
  document: { id: string; title: string; author: string; kind: Kind };
  highlights: [number, number][];
  score: number;
  semantic: { rank: number; similarity: number } | null;
  keyword: { rank: number; score: number } | null;
}

export type SearchMode = "hybrid" | "semantic" | "keyword";

export interface SearchResult {
  id: string;
  items: Hit[];
  warnings: string[];
  timings: Record<string, number>;
  words: { text: string; weight: number }[];
  candidates: { semantic: number; keyword: number };
}

export interface Chunking {
  strategy: "structural" | "recursive" | "semantic" | "fixed";
  size: number;
  overlap: number;
}

export interface IndexStatus {
  chunking: Chunking;
  passages: number;
  documents: number;
  average_tokens: number;
  outdated_documents: number;
  model: { provider: string; name: string; dimensions: number } | null;
}

export interface Scope {
  documents?: string[];
  collections?: string[];
}

export interface Conversation {
  id: string;
  title: string;
  filters: Scope;
  created_at: string;
  updated_at: string;
}

export interface Citation {
  number: number;
  document_id: string | null;
  version_id: string | null;
  title: string;
  kind: Kind;
  quote: string;
  start: number;
  end: number;
  page: number | null;
  location: string;
  section: string[];
  outdated: boolean;
  deleted: boolean;
}

export interface Statement {
  text: string;
  citations: number[];
  problems: ("no_source" | "wrong_quote" | "number")[];
}

export interface Answer {
  id: string;
  conversation_id: string;
  kind: "question" | "summary";
  question: string;
  searched: string;
  status: "working" | "answered" | "insufficient" | "unverified" | "stopped" | "failed";
  statements: Statement[];
  citations: Citation[];
  error: string;
  passages_read: number;
  passages_total: number | null;
  model: string;
  input_tokens: number;
  output_tokens: number;
  cost_usd: number | null;
  timings: Record<string, number>;
  feedback: 1 | -1 | null;
  feedback_note: string;
  created_at: string;
}

export interface DetailedConversation extends Conversation {
  answers: Answer[];
}

export interface LanguageModel {
  provider: string | null;
  name: string | null;
}

export type EntityKind = "person" | "organization" | "place" | "project" | "technology" | "concept" | "event" | "publication" | "date";

export type RelationKind =
  | "developed_by"
  | "belongs_to"
  | "depends_on"
  | "located_in"
  | "cites"
  | "complements"
  | "contradicts"
  | "application_of"
  | "evolution_of"
  | "related_to";

export interface EntityRef {
  id: string;
  name: string;
  kind: EntityKind;
}

export interface GraphNode extends EntityRef {
  mentions: number;
  documents: number;
}

export interface GraphEdge {
  id: string;
  source: string;
  target: string;
  kind: RelationKind;
  evidence: number;
}

/** Two entities that share passages although no document states a relation. */
export interface Suspicion {
  source: string;
  target: string;
  passages: number;
}

export interface GraphData {
  total: number;
  nodes: GraphNode[];
  edges: GraphEdge[];
  suspected: Suspicion[];
}

export interface Quoted {
  document_id: string;
  title: string;
  document_kind: Kind;
  version_id: string;
  page: number | null;
  start: number;
  end: number;
  quote: string;
}

export interface DetailedEntity extends EntityRef {
  names: string[];
  relations: { id: string; kind: RelationKind; outgoing: boolean; entity: EntityRef; evidence: number }[];
  mentions: Quoted[];
}

export interface DetailedRelation {
  id: string;
  kind: RelationKind;
  source: EntityRef;
  target: EntityRef;
  evidence: Quoted[];
}

export interface GraphStatus {
  automatic: boolean;
  documents: { id: string; title: string; kind: Kind; done: number; waiting: number; failed: number; error: string | null }[];
  average_ms: number | null;
}
