import type { Answer } from "@/lib/types";

const ROW = 9;
const WIDTH = 132;

/** One line for each sentence, joined to the quotations that support it. */
export function EvidenceMap({ answer, active }: { answer: Answer; active?: number }) {
  const { statements, citations } = answer;
  const longest = Math.max(...statements.map((s) => s.text.length), 1);
  const height = Math.max(statements.length, citations.length) * ROW + 4;
  const left = (i: number) => (height - statements.length * ROW) / 2 + i * ROW + ROW / 2;
  const right = (i: number) => (height - citations.length * ROW) / 2 + i * ROW + ROW / 2;
  return (
    <svg viewBox={`0 0 ${WIDTH} ${height}`} width={WIDTH} height={height} role="img" aria-label="Which quotation supports each sentence" className="max-w-full">
      {statements.map((statement, i) => {
        const length = 10 + (statement.text.length / longest) * 42;
        const proven = statement.citations.length > 0;
        return (
          <g key={i}>
            <line x1={56 - length} x2={56} y1={left(i)} y2={left(i)} strokeWidth="3" className={proven ? "stroke-ink" : "stroke-muted"} strokeDasharray={proven ? undefined : "2 2"} />
            {statement.citations.map((number) => {
              const to = right(citations.findIndex((c) => c.number === number));
              return (
                <path
                  key={number}
                  d={`M58 ${left(i)} C 84 ${left(i)}, 88 ${to}, 116 ${to}`}
                  fill="none"
                  className="stroke-apricot"
                  strokeWidth={active === number ? 1.8 : 0.8}
                  opacity={active && active !== number ? 0.25 : 1}
                />
              );
            })}
          </g>
        );
      })}
      {citations.map((citation, i) => (
        <rect key={citation.number} x="117" y={right(i) - 3} width="6" height="6" className={active === citation.number ? "fill-ink" : "fill-apricot"} />
      ))}
    </svg>
  );
}
