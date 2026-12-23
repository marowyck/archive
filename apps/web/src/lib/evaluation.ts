import type { Evaluation, Metric } from "./types";
import { formatNumber, label } from "./utils";

/** `share` goes from 0 to 1, and more is better. */
export const METRICS: Record<Metric, { name: string; explanation: string; share: boolean }> = {
  recall: { name: "Recall", explanation: "Expected quotations that were found", share: true },
  precision: { name: "Precision", explanation: "Passages found that have an expected quotation. One quotation in five passages gives 0.20", share: true },
  reciprocal_rank: { name: "MRR", explanation: "1 when the right passage is first, 0.5 when it is second", share: true },
  ndcg: { name: "NDCG", explanation: "How close the order is to the best one", share: true },
  refused: { name: "Right to answer", explanation: "Answered what can be answered, and refused the rest", share: true },
  citation_accuracy: { name: "Citations", explanation: "Sentences whose quotations are in the source and support its numbers", share: true },
  evidence_cited: { name: "Right source", explanation: "Expected quotations that the answers cite", share: true },
  faithfulness: { name: "Faithful", explanation: "Sentences that the sources support", share: true },
  answer_relevance: { name: "Relevant", explanation: "Answers that give what was asked", share: true },
  context_relevance: { name: "Context", explanation: "Passages that help to answer", share: true },
  correctness: { name: "Correct", explanation: "Answers that say the same as the expected one", share: true },
  search_ms: { name: "Search time", explanation: "Average time of a search", share: false },
  answer_ms: { name: "Answer time", explanation: "Average time of an answer", share: false },
  input_tokens: { name: "Tokens read", explanation: "Average for each answer", share: false },
  output_tokens: { name: "Tokens written", explanation: "Average for each answer", share: false },
};

export const GROUPS: [name: string, metrics: Metric[]][] = [
  ["Search", ["recall", "reciprocal_rank", "ndcg", "precision", "search_ms"]],
  ["Answers, checked by code", ["refused", "citation_accuracy", "evidence_cited", "answer_ms", "input_tokens", "output_tokens"]],
  ["Answers, judged by the model", ["faithfulness", "answer_relevance", "context_relevance", "correctness"]],
];

export function formatMetric(metric: Metric, value: number | null | undefined): string {
  if (value === null || value === undefined) return "n/a";
  if (METRICS[metric].share) return value.toFixed(2);
  if (metric.endsWith("_ms")) return value < 1000 ? `${Math.round(value)} ms` : `${(value / 1000).toFixed(1)} s`;
  return formatNumber(Math.round(value));
}

/** The best value of a metric among runs, when there is one. */
export function best(metric: Metric, evaluations: Evaluation[]): number | undefined {
  const values = evaluations.map((e) => e.metrics[metric]).filter((v): v is number => typeof v === "number");
  if (values.length < 2 || new Set(values.map((v) => formatMetric(metric, v))).size === 1) return undefined;
  return METRICS[metric].share ? Math.max(...values) : Math.min(...values);
}

export function describe({ settings, corpus }: Evaluation): string {
  const chunking = settings.chunking ?? corpus.chunking;
  const mode = { hybrid: "Meaning and words", semantic: "Meaning", keyword: "Words" }[settings.mode];
  const parts = [settings.rerank ? `${mode}, reranked` : mode, `first ${settings.k}`];
  if (chunking) parts.push(`${label(chunking.strategy).toLowerCase()} ${chunking.size}/${chunking.overlap}`);
  return parts.join(", ");
}
