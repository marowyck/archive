import { formatNumber, plural } from "@/lib/utils";
import { landing } from "./data";

const FILLS = [
  "M0 6h12",
  "M-3 15 15 -3M-3 3 3 -3M9 15 15 9",
  "M6 5.500h1M0 .5h1",
  "M0 6h5M7 6h5M3 0h6M3 12h6",
  "M6 0v12",
  "M0 6q3 -5 6 0t6 0",
];

const LEAST = 48;

/** The subjects of the six books as layers of ground. The thickness is the number of passages. */
export function Strata() {
  const topics = landing.topics;
  const total = topics.reduce((sum, t) => sum + t.passages, 0);
  const heights = topics.map((t) => Math.max(LEAST, Math.round((t.passages / total) * 760)));
  const tops = heights.map((_, i) => heights.slice(0, i).reduce((sum, h) => sum + h, 0));
  const height = tops[tops.length - 1] + heights[heights.length - 1];
  return (
    <div className="border">
      <ol className="lg:grid lg:grid-cols-[18rem_1fr]">
        <li aria-hidden className="hidden border-r lg:block">
          <svg viewBox={`0 0 288 ${height}`} preserveAspectRatio="none" className="block h-full w-full">
            <defs>
              {topics.map((topic, i) => (
                <pattern key={topic.words.join()} id={`layer-${i}`} width="12" height="12" patternUnits="userSpaceOnUse">
                  <path d={FILLS[i % FILLS.length]} fill="none" className={color(topic.documents)} strokeWidth="1" />
                </pattern>
              ))}
            </defs>
            {topics.map((topic, i) => (
              <path key={topic.words.join()} d={wave(tops[i], heights[i], i)} fill={`url(#layer-${i})`} className={color(topic.documents)} strokeWidth="1.200" />
            ))}
          </svg>
        </li>
        <li>
          <ol>
            {topics.map((topic, i) => (
              <li key={topic.words.join()} className="flex items-center justify-between gap-6 border-b px-5 py-2 last:border-0" style={{ minHeight: heights[i] }}>
                <span className="display min-w-0 text-xl sm:text-2xl">{topic.words.slice(0, 4).join(", ")}</span>
                <span className="shrink-0 text-right text-[11px] text-muted">
                  {plural(topic.passages, "passage")}
                  <span className="block">{plural(topic.documents, "book")}</span>
                </span>
              </li>
            ))}
          </ol>
        </li>
      </ol>
      <p className="border-t px-5 py-3 text-[11px] text-muted">Groups of {formatNumber(total)} passages, made from their vectors without a language model. <span className="text-sky">Blue</span> ones are in more than one book. The last one is the licence that every file carries.</p>
    </div>
  );
}

const color = (books: number) => (books > 1 ? "stroke-sky" : "stroke-lavender");

function wave(top: number, height: number, i: number) {
  const bend = (y: number, n: number) => (y === 0 ? 0 : Math.sin(n * 1.7) * 9);
  const [a, b] = [bend(top, i), bend(top + height, i + 1)];
  return `M0 ${top}Q72 ${top - a} 144 ${top}T288 ${top}V${top + height}Q216 ${top + height + b} 144 ${top + height}T0 ${top + height}Z`;
}
