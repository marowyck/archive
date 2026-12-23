import { cn } from "@/lib/utils";

/** A part of the sheet: a rule, a heading and what follows it. */
export function Section({ id, title, children, intro, className }: { id: string; title: string; intro?: React.ReactNode; children: React.ReactNode; className?: string }) {
  return (
    <section id={id} aria-labelledby={`${id}-title`} className={cn("sheet scroll-mt-6 border-t py-20 sm:py-28", className)}>
      <div className="mb-12 grid gap-6 lg:grid-cols-[1.2fr_1fr] lg:items-end">
        <h2 id={`${id}-title`} className="display text-[clamp(2.4rem,5.4vw,4.6rem)]">
          {title}
        </h2>
        {intro && <p className="reading max-w-xl text-muted">{intro}</p>}
      </div>
      {children}
    </section>
  );
}
