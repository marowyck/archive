import { refused } from "./data";

const CASES = [
  { mark: "kept", title: "The quotation is there", text: "The sentence appears with a number. The number opens the document with the words marked.", color: "text-apricot" },
  { mark: "removed", title: "It is not there", text: "The quotation is dropped. A sentence without any source says so.", color: "text-critical" },
  { mark: "refused", title: "Nothing answers it", text: refused ? `“${refused.question}” got no answer from these books, because they do not have one.` : "Archive says that there is not enough evidence.", color: "text-muted" },
] as const;

/** What happens to each quotation that a model writes. */
export function Proof() {
  return (
    <ol className="grid gap-px border bg-line md:grid-cols-3">
      {CASES.map(({ mark, title, text, color }) => (
        <li key={mark} className="bg-ground p-6 sm:p-8">
          <Glyph name={mark} className={`h-36 w-full ${color}`} />
          <h3 className="display mt-6 text-2xl">{title}</h3>
          <p className="reading mt-2 text-muted">{text}</p>
        </li>
      ))}
    </ol>
  );
}

/** Lines of a document on the right, and the words of the model looking for their place. */
function Glyph({ name, className }: { name: (typeof CASES)[number]["mark"]; className: string }) {
  const lines = [22, 36, 50, 64, 78, 92, 106];
  return (
    <svg aria-hidden viewBox="0 0 300 130" fill="none" className={className}>
      <g className="stroke-edge" strokeWidth="5">
        {lines.map((y, i) => (
          <path key={y} d={`M190 ${y}h${[92, 84, 96, 70, 90, 80, 52][i]}`} />
        ))}
      </g>
      <path d="M178 8h116v114H178z" className="stroke-line" />
      <g stroke="currentColor">
        {name === "kept" && (
          <>
            <path d="M10 64h70" strokeWidth="5" />
            <path d="M88 64h96" className="flow" strokeWidth="1.500" />
            <path d="M190 64h70" strokeWidth="9" />
            <circle cx="88" cy="64" r="3.500" fill="currentColor" />
          </>
        )}
        {name === "removed" && (
          <>
            <path d="M10 64h70" strokeWidth="5" strokeDasharray="5 4" />
            <path d="M88 64h40" strokeWidth="1.500" strokeDasharray="3 5" />
            <path d="M136 54l20 20M156 54l-20 20" strokeWidth="2.500" />
          </>
        )}
        {name === "refused" && (
          <>
            <circle cx="60" cy="64" r="30" strokeWidth="1.500" />
            <circle cx="60" cy="64" r="44" strokeWidth="1" strokeDasharray="1 7" strokeLinecap="round" />
            <path d="M42 64h36" strokeWidth="5" />
          </>
        )}
      </g>
    </svg>
  );
}
