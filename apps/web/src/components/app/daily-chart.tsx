"use client";

import { useState } from "react";
import { cn, formatNumber } from "@/lib/utils";

const DAY = new Intl.DateTimeFormat("en-US", { month: "short", day: "numeric", timeZone: "UTC" });
const HEIGHT = 96;

/** The top of the axis: a round number that is not smaller than the largest value. */
export function ceiling(value: number): number {
  if (value <= 4) return 4;
  const unit = 10 ** Math.floor(Math.log10(value));
  return [1, 2, 4, 5, 10].map((n) => n * unit).find((n) => n >= value) as number;
}

/** One measure for each day. The days are in the table below every chart too. */
export function DailyChart({ title, days }: { title: string; days: { day: string; value: number }[] }) {
  const [active, setActive] = useState<number>();
  const top = ceiling(Math.max(...days.map((d) => d.value)));
  const total = days.reduce((sum, d) => sum + d.value, 0);
  const shown = active === undefined ? undefined : days[active];
  const name = (day: string) => DAY.format(new Date(`${day}T00:00:00Z`));

  function move(event: React.KeyboardEvent) {
    const step = { ArrowLeft: -1, ArrowRight: 1 }[event.key];
    if (!step) return;
    event.preventDefault();
    setActive(Math.min(days.length - 1, Math.max(0, (active ?? days.length) + step)));
  }

  return (
    <figure className="min-w-0 bg-panel p-4">
      <figcaption className="mb-4">
        <span className="tag text-muted">{title}</span>
        <span className="dot mt-2 block text-[2.6rem] leading-none">{formatNumber(shown?.value ?? total)}</span>
        <span className="mt-2 block text-[11px] text-muted" aria-live="polite">
          {shown ? name(shown.day) : `In ${days.length} days`}
        </span>
      </figcaption>
      <div className="flex gap-2">
        <div
          role="group"
          tabIndex={0}
          aria-label={`${title} for each day. Use the arrow keys to read them.`}
          className="relative flex min-w-0 flex-1 items-end border-b border-edge"
          style={{ height: HEIGHT }}
          onKeyDown={move}
          onBlur={() => setActive(undefined)}
          onPointerLeave={() => setActive(undefined)}
        >
          <span aria-hidden className="absolute inset-x-0 top-0 border-t" />
          <span aria-hidden className="absolute inset-x-0 top-1/2 border-t" />
          {days.map((d, i) => (
            <span key={d.day} onPointerEnter={() => setActive(i)} className="relative flex h-full min-w-0 flex-1 items-end justify-center px-px">
              <span className={cn("w-full max-w-6 rounded-t-[4px]", active === i ? "bg-lavender" : "bg-chart")} style={{ height: d.value === 0 ? 0 : `max(2px, ${(d.value / top) * 100}%)` }} />
            </span>
          ))}
        </div>
        <div aria-hidden className="figures relative w-7 shrink-0 text-[10px] text-muted">
          <span className="absolute top-0 -translate-y-1/2">{formatNumber(top)}</span>
          <span className="absolute top-1/2 -translate-y-1/2">{formatNumber(top / 2)}</span>
        </div>
      </div>
      <div aria-hidden className="mr-9 mt-1.5 flex justify-between text-[10px] text-muted">
        <span>{name(days[0].day)}</span>
        <span>{name(days[days.length - 1].day)}</span>
      </div>
    </figure>
  );
}
