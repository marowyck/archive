const OLD = [60, 34, 82, 48, 70, 40, 90, 52, 66];
const CHANGED = 3;

/** Two versions of a document as tapes. Only the passage that changed is read again. */
export function Versions() {
  const starts = OLD.map((_, i) => OLD.slice(0, i).reduce((a, b) => a + b, 0) + i * 6);
  const shift = (i: number) => (i > CHANGED ? 26 : 0);
  return (
    <div className="border">
      <svg viewBox="-20 0 680 190" className="block w-full" role="img" aria-label="Version one and version two of a document. One passage changed and the others keep their vectors.">
        <g className="fill-muted font-mono text-[10px]">
          <text x="0" y="24">Version 1</text>
          <text x="0" y="178">Version 2</text>
        </g>
        {OLD.map((width, i) => {
          const [from, to] = [starts[i], starts[i] + shift(i)];
          const changed = i === CHANGED;
          return (
            <g key={from}>
              <rect x={from} y="36" width={width} height="26" className={changed ? "fill-edge" : "fill-lavender"} opacity={changed ? 1 : 0.75} />
              <rect x={to} y="132" width={changed ? width + 26 : width} height="26" className={changed ? "fill-mint" : "fill-lavender"} opacity={changed ? 1 : 0.75} />
              <path d={`M${from + width / 2} 66C${from + width / 2} 98 ${to + width / 2} 98 ${to + width / 2} 128`} fill="none" className={changed ? "stroke-mint flow" : "stroke-edge"} strokeWidth={changed ? 1.6 : 1} />
            </g>
          );
        })}
      </svg>
      <dl className="grid gap-px border-t bg-line md:grid-cols-3">
        {[
          ["The old one stays", "An answer always opens the version that it quoted, even after a newer one arrives."],
          ["Only changes are read", "A passage that did not change keeps its vector, so an update of a long document is quick."],
          ["Compare them", "See the words that were added and removed, and how many answers quote the earlier text."],
        ].map(([name, text]) => (
          <div key={name} className="bg-ground p-6">
            <dt className="display text-2xl">{name}</dt>
            <dd className="reading mt-2 text-muted">{text}</dd>
          </div>
        ))}
      </dl>
    </div>
  );
}
