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
  /** Between 0 and 1, when a second model read this passage with the question. */
  rerank: number | null;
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
  problems: ("no_source" | "wrong_quote" | "number" | "name")[];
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

export interface Topic {
  words: string[];
  passages: number;
  documents: number;
  examples: Quoted[];
}

export interface Topics {
  passages: number;
  read: number;
  topics: Topic[];
}

export type Recurring = EntityRef & { documents: number; passages: number };

export interface Contradictions {
  waiting: number;
  done: number;
  failed: number;
  error: string;
  items: { id: string; explanation: string; model: string; sides: [Quoted, Quoted] }[];
}

export interface Related {
  similar: {
    id: string;
    title: string;
    kind: Kind;
    passages: number;
    similarity: number;
    pairs: { similarity: number; here: Quoted; there: Quoted }[];
    entities: EntityRef[];
  }[];
  complements: { id: string; title: string; kind: Kind; entities: EntityRef[] }[];
}

type Part = ["same" | "added" | "removed", string];

export interface Comparison {
  before: { id: string; number: number; created_at: string; words: number };
  after: { id: string; number: number; created_at: string; words: number };
  counts: Record<"same" | "changed" | "added" | "removed", number>;
  changes: ({ kind: "same" | "changed" | "added" | "removed"; text: string; parts: Part[]; page: number | null; start: number; end: number } | { kind: "skipped"; count: number })[];
  passages: { total: number; unchanged: number };
  readings: { total: number; unchanged: number };
  citations: number;
}

export interface DatasetCase {
  id: string;
  question: string;
  answer: string;
  evidence: { document_id: string; quote: string; title: string | null }[];
}

export interface Dataset {
  id: string;
  name: string;
  description: string;
  created_at: string;
  questions: number;
}

export interface DetailedDataset extends Omit<Dataset, "questions"> {
  cases: DatasetCase[];
  evaluations: Evaluation[];
}

export type Metric =
  | "precision"
  | "recall"
  | "reciprocal_rank"
  | "ndcg"
  | "refused"
  | "citation_accuracy"
  | "evidence_cited"
  | "faithfulness"
  | "answer_relevance"
  | "context_relevance"
  | "correctness"
  | "search_ms"
  | "answer_ms"
  | "input_tokens"
  | "output_tokens";

export interface Evaluation {
  id: string;
  dataset_id: string;
  name: string;
  status: "waiting" | "running" | "done" | "failed";
  error: string;
  settings: { chunking: Chunking | null; mode: SearchMode; k: number; rerank: boolean; answers: boolean; judge: boolean };
  models: Partial<Record<"embedding" | "reranker" | "answers" | "engine", string | null>>;
  corpus: { documents?: number; passages?: number; average_tokens?: number; chunking?: Chunking };
  metrics: Partial<Record<Metric, number | null>> & { questions?: number; unanswerable?: number; outdated?: number };
  progress: number;
  total: number;
  created_at: string;
  started_at: string | null;
  finished_at: string | null;
}

export type EvaluationResult = Partial<Record<Metric, number>> & {
  case: string;
  question: string;
  expected_answer: string;
  answerable: boolean;
  missing: number;
  warnings: string[];
  found: { document_id: string; title: string; start: number; end: number; page: number | null; relevant: boolean }[];
  status?: string;
  statements?: { text: string; citations: number[]; problems: string[] }[];
  judge_error?: string;
};

export interface DetailedEvaluation extends Evaluation {
  results: EvaluationResult[];
}

export interface StageTime {
  name: string;
  usual_ms: number | null;
  slow_ms: number | null;
}

export interface Analytics {
  days: number;
  contents: Record<"documents" | "versions" | "passages" | "vectors" | "entities" | "bytes", number>;
  daily: { day: string; documents: number; searches: number; answers: number }[];
  processing: (StageTime & { done: number; failed: number })[];
  searches: { total: number; empty: number; warned: number; stages: (StageTime & { count: number })[] };
  answers: {
    by_status: Record<string, number>;
    stages: (StageTime & { count: number })[];
    models: { model: string; answers: number; input_tokens: number; output_tokens: number; cost_usd: number | null }[];
    good: number;
    bad: number;
  };
  graph: { done: number; failed: number; usual_ms: number | null; slow_ms: number | null };
  failures: { id: string; title: string; kind: Kind; error: string; at: string }[];
}

export interface PastSearch {
  id: string;
  query: string;
  mode: string;
  results: number;
  total_ms: number | null;
  answer: string | null;
  feedback: number | null;
  created_at: string;
}

export interface SearchTrace {
  id: string;
  query: string;
  mode: string;
  created_at: string;
  timings: Record<string, number>;
  warnings: string[];
  words: { text: string; weight: number }[];
  models: { embedding?: string | null; reranker?: string | null };
  candidates: { semantic: number; keyword: number };
  passages: {
    score: number;
    rerank: number | null;
    semantic: [rank: number, similarity: number] | null;
    keyword: [rank: number, score: number] | null;
    document_id: string | null;
    title: string | null;
    document_kind: Kind;
    version_id: string | null;
    page: number | null;
    start: number;
    end: number;
    quote: string;
    current: boolean;
  }[];
  answer: {
    conversation_id: string;
    question: string;
    status: string;
    error: string;
    model: string;
    passages_read: number;
    input_tokens: number;
    output_tokens: number;
    timings: Record<string, number>;
  } | null;
}
