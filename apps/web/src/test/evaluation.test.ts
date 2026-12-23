import { describe as suite, expect, test } from "vitest";
import { best, describe, formatMetric, GROUPS, METRICS } from "@/lib/evaluation";
import type { Evaluation } from "@/lib/types";

const run = (metrics: Evaluation["metrics"], settings: Partial<Evaluation["settings"]> = {}): Evaluation => ({
  id: "e",
  dataset_id: "d",
  name: "",
  status: "done",
  error: "",
  settings: { chunking: null, mode: "hybrid", k: 5, rerank: false, answers: false, judge: false, ...settings },
  models: {},
  corpus: { chunking: { strategy: "structural", size: 320, overlap: 40 } },
  metrics,
  progress: 1,
  total: 1,
  created_at: "",
  started_at: null,
  finished_at: null,
});

suite("evaluations", () => {
  test("a measure that was not made is not zero", () => {
    expect(formatMetric("recall", null)).toBe("n/a");
    expect(formatMetric("recall", 0)).toBe("0.00");
    expect(formatMetric("search_ms", 142.6)).toBe("143 ms");
    expect(formatMetric("answer_ms", 12_340)).toBe("12.3 s");
    expect(formatMetric("input_tokens", 2811.4)).toBe("2,811");
  });

  test("more is better for shares, and less for time", () => {
    const runs = [run({ recall: 0.5, search_ms: 100 }), run({ recall: 0.9, search_ms: 900 })];
    expect(best("recall", runs)).toBe(0.9);
    expect(best("search_ms", runs)).toBe(100);
  });

  test("nothing is best when values look the same or there is only one", () => {
    expect(best("recall", [run({ recall: 0.901 }), run({ recall: 0.902 })])).toBeUndefined();
    expect(best("recall", [run({ recall: 0.9 }), run({ recall: null })])).toBeUndefined();
  });

  test("a run is described by what makes it different", () => {
    expect(describe(run({}))).toBe("Meaning and words, first 5, structural 320/40");
    expect(describe(run({}, { rerank: true, chunking: { strategy: "fixed", size: 128, overlap: 0 } }))).toBe("Meaning and words, reranked, first 5, fixed 128/0");
  });

  test("every measure is shown once", () => {
    expect(GROUPS.flatMap(([, metrics]) => metrics).sort()).toEqual(Object.keys(METRICS).sort());
  });
});
