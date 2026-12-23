import type { Hit } from "@/lib/types";
import { FusionGraph } from "../micro/fusion-graph";
import { answered } from "./data";

/** The real ranks of the first question of the page. */
export function Ranking() {
  const asked = answered[0];
  const hits = asked.hits.map((hit) => ({ id: hit.passage, semantic: hit.semantic && { rank: hit.semantic, similarity: 0 }, keyword: hit.keyword && { rank: hit.keyword, score: 0 } })) as unknown as Hit[];
  return (
    <div className="grid gap-px border bg-line lg:grid-cols-[1.1fr_1fr]">
      <div className="screen grid place-items-center p-6 sm:p-10">
        <div className="w-full max-w-lg [&_svg]:max-w-none">
          <FusionGraph hits={hits} />
        </div>
      </div>
      <dl className="grid content-center gap-8 bg-ground p-6 sm:p-10">
        {[
          ["By meaning", "text-lavender", "The question becomes a vector, and the nearest passages come first. It works across languages and with other words."],
          ["By words", "text-sky", "Full-text search in the language of each document. A rare word counts more than a common one, so names and numbers are found."],
          ["Together", "text-ink", "Only the positions are joined, because the two scores have different scales. A passage near the top of both lists wins."],
        ].map(([name, color, text]) => (
          <div key={name}>
            <dt className={`display text-3xl ${color}`}>{name}</dt>
            <dd className="reading mt-2 text-muted">{text}</dd>
          </div>
        ))}
      </dl>
      <p className="bg-ground px-6 py-3 text-[11px] text-muted lg:col-span-2">
        The real ranks for “{asked.question}”. The app shows this for every search.
      </p>
    </div>
  );
}
