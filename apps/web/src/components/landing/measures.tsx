import { describe, formatMetric, METRICS } from "@/lib/evaluation";
import type { Evaluation, Metric } from "@/lib/types";
import { formatNumber } from "@/lib/utils";
import { landing } from "./data";

const SHOWN: Metric[] = ["recall", "reciprocal_rank", "ndcg", "search_ms"];

/** Real runs over the six books, the best and the worse ones. */
export function Measures() {
  const runs = landing.evaluations.toSorted((a, b) => (b.metrics.recall ?? 0) - (a.metrics.recall ?? 0));
  const usual = runs.find((r) => r.settings.mode === "hybrid" && !r.settings.rerank && !r.settings.chunking);
  return (
    <div className="border">
      <div role="region" aria-label="Results of each configuration" tabIndex={0} className="overflow-x-auto">
        <table className="w-full min-w-[44rem] text-left">
          <thead className="text-[11px] text-muted">
            <tr className="border-b">
              <th scope="col" className="px-5 py-3 font-normal">Configuration</th>
              <th scope="col" className="w-2/5 px-5 py-3 font-normal">Quotations found</th>
              {SHOWN.map((m) => (
                <th key={m} scope="col" className="px-4 py-3 text-right font-normal">
                  {METRICS[m].name}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {runs.map((run) => {
              const share = run.metrics.recall ?? 0;
              return (
                <tr key={JSON.stringify(run.settings)} className="border-b last:border-0">
                  <th scope="row" className="px-5 py-3.5 font-normal">
                    {describe(run as Evaluation)}
                    {run === usual && <span className="block text-[11px] text-muted">What Archive uses</span>}
                  </th>
                  <td className="px-5">
                    <span aria-hidden className="flex gap-[3px]">
                      {Array.from({ length: 24 }, (_, i) => (
                        <span key={i} className={`h-4 flex-1 rounded-[1px] ${i < Math.round(share * 24) ? "bg-chart" : "bg-line"}`} />
                      ))}
                    </span>
                  </td>
                  {SHOWN.map((m) => (
                    <td key={m} className="figures px-4 text-right">
                      {formatMetric(m, run.metrics[m])}
                    </td>
                  ))}
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <p className="border-t px-5 py-3 text-[11px] text-muted">
        27 questions, asked over {landing.books.length} books with {formatNumber(landing.passages.length)} passages, written for this test. It is too small to rank methods in general. Make your own from your documents.
      </p>
    </div>
  );
}
