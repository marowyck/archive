import run from "@/data/landing.json";
import type { Evaluation, GraphData, RelationKind } from "@/lib/types";

/** Written by scripts/export_landing.py from a real workspace. Nothing here is typed by hand. */
export interface Citation {
  number: number;
  book: number;
  page: number | null;
  section: string | never[];
  start: number;
  before: string;
  quote: string;
  after: string;
}

export interface Asked {
  question: string;
  status: string;
  place: [number, number];
  statements: { text: string; citations: number[]; problems: string[] }[];
  citations: Citation[];
  read: number;
  model: string;
  ms: number;
  search_ms: number;
  hits: { passage: number; semantic: number | null; keyword: number | null; cited: boolean }[];
}

interface Landing {
  books: { title: string; author: string; year: string; kind: string; words: number; pages: number | null; characters: number; steps: { name: string; status: string; ms: number | null }[] }[];
  passages: [x: number, y: number, book: number][];
  tape: [start: number, end: number][];
  tape_book: number;
  questions: Asked[];
  topics: { words: string[]; passages: number; documents: number }[];
  evaluations: Pick<Evaluation, "settings" | "corpus" | "models" | "metrics">[];
  graph: GraphData;
  sentences: { source: string; target: string; kind: RelationKind; text: string }[];
}

export const landing = run as unknown as Landing;
const doubted = (q: Asked) => q.statements.some((s) => s.problems.includes("name"));
export const answered = landing.questions.filter((q) => q.status === "answered" && !doubted(q));
/** The quotation is real and the sentence is not: it gives the name of someone else. */
export const wrong = landing.questions.find(doubted);
export const refused = landing.questions.find((q) => q.status === "insufficient");
