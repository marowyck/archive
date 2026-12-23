import type { Hit } from "@/lib/types";

const ROW = 22;
const SHOWN = 10;

/**
 * Three columns of ranks: by meaning, by words, and the result. A line joins each passage to the
 * place it had in each ranking, so it is clear why it ended up where it did.
 */
export function FusionGraph({ hits, active }: { hits: Hit[]; active?: number }) {
  const shown = hits.slice(0, SHOWN);
  const deepest = Math.max(...shown.map((h) => Math.max(h.semantic?.rank ?? 0, h.keyword?.rank ?? 0)), shown.length);
  const height = Math.max(shown.length * ROW, 120) + 34;
  // Ranks are spread by their square root: the first places need more room than the last.
  const at = (rank: number) => 34 + (Math.sqrt(rank - 1) / Math.sqrt(Math.max(1, deepest - 1))) * (height - 50);
  const end = (index: number) => 34 + index * ROW;
  return (
    <svg viewBox={`0 0 340 ${height}`} className="w-full max-w-md font-mono text-[9px]" role="img" aria-label="How the two rankings were joined">
      <g className="fill-muted" textAnchor="middle">
        <text x="42" y="12">Meaning</text>
        <text x="170" y="12">Result</text>
        <text x="298" y="12">Words</text>
      </g>
      {[42, 298].map((x) => (
        <line key={x} x1={x} x2={x} y1="26" y2={height - 8} className="stroke-line" strokeDasharray="1 4" />
      ))}
      {shown.map((hit, i) => {
        const strong = active === undefined ? i === 0 : active === i;
        const sides = [
          { x: 42, rank: hit.semantic?.rank, color: "stroke-lavender fill-lavender", text: 26 },
          { x: 298, rank: hit.keyword?.rank, color: "stroke-sky fill-sky", text: 314 },
        ];
        return (
          <g key={hit.id} opacity={strong ? 1 : 0.42}>
            {sides.map(
              ({ x, rank, color, text }) =>
                rank && (
                  <g key={x} className={color}>
                    <path d={`M${x} ${at(rank)}C${(x + 170) / 2} ${at(rank)} ${(x + 170) / 2} ${end(i)} ${x < 170 ? 158 : 182} ${end(i)}`} fill="none" strokeWidth={strong ? 1.6 : 0.9} />
                    <circle cx={x} cy={at(rank)} r="2.500" stroke="none" />
                    <text x={text} y={at(rank) + 3} textAnchor="middle" stroke="none">
                      {rank}
                    </text>
                  </g>
                ),
            )}
            <rect x="160" y={end(i) - 8} width="20" height="16" rx="2" className="fill-raised stroke-edge" />
            <text x="170" y={end(i) + 3} textAnchor="middle" className="fill-ink">
              {i + 1}
            </text>
          </g>
        );
      })}
    </svg>
  );
}
