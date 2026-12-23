import Link from "next/link";
import { Atlas } from "@/components/landing/atlas";
import { Ingest } from "@/components/landing/ingest";
import { Install } from "@/components/landing/install";
import { Measures } from "@/components/landing/measures";
import { Privacy } from "@/components/landing/privacy";
import { Proof } from "@/components/landing/proof";
import { Ranking } from "@/components/landing/ranking";
import { Relations } from "@/components/landing/relations";
import { Section } from "@/components/landing/section";
import { Strata } from "@/components/landing/strata";
import { Title } from "@/components/landing/title";
import { Versions } from "@/components/landing/versions";
import { Logo } from "@/components/micro/marks";
import { Button } from "@/components/ui/button";

const SOURCE = "https://github.com/marowyck/archive";
const LINKS = [
  ["#search", "Search"],
  ["#citations", "Citations"],
  ["#graph", "Graph"],
  ["#quality", "Quality"],
  ["#install", "Install"],
];

export default function LandingPage() {
  return (
    <div className="grain">
      <header className="sheet flex h-16 items-center justify-between gap-6">
        <Link href="/" className="flex items-center gap-3">
          <Logo className="size-7" />
          <span className="dot text-xl leading-none">Archive</span>
        </Link>
        <nav aria-label="Sections" className="hidden gap-6 text-muted md:flex">
          {LINKS.map(([href, name]) => (
            <a key={href} href={href} className="hover:text-ink">
              {name}
            </a>
          ))}
        </nav>
        <Link href="/login" className="underline-offset-4 hover:underline">
          Sign in
        </Link>
      </header>
      <main>
        <div className="sheet border-t pb-20 pt-12 sm:pb-28 sm:pt-16">
          <Title />
          <div className="mb-14 mt-8 grid gap-8 lg:grid-cols-[1.2fr_1fr] lg:items-end">
            <p className="reading max-w-2xl text-lg text-muted">Archive keeps your documents, answers questions about them, and shows the exact words behind each sentence. It is open source and runs on your computer.</p>
            <div className="flex flex-wrap gap-3 lg:justify-end">
              <Button asChild variant="primary" size="lg">
                <Link href="/register">Create an account</Link>
              </Button>
              <Button asChild size="lg">
                <a href={SOURCE}>View source</a>
              </Button>
            </div>
          </div>
          <Atlas />
        </div>
        <Section id="ingestion" title="A book becomes passages" intro="Each file is read in nine steps. If one fails you see which, and processing continues from there.">
          <Ingest />
        </Section>
        <Section id="search" title="Two searches, one list" intro="Meaning finds what you describe. Words find what you name. Each covers what the other misses.">
          <Ranking />
        </Section>
        <Section id="citations" title="No quotation, no source" intro="A model can invent a quotation. So the code looks for each one in the document, letter by letter, before you see it.">
          <Proof />
        </Section>
        <Section id="graph" title="People, machines, ideas" intro="A relation enters the graph only with the sentence that says it. Choose one to read it.">
          <Relations />
        </Section>
        <Section id="discover" title="What the shelf is about" intro="Archive groups passages by subject, shows documents that resemble each other, and points at passages that may disagree.">
          <Strata />
        </Section>
        <Section id="versions" title="Nothing is overwritten" intro="A new file is a new version. The earlier one stays readable, with everything that was quoted from it.">
          <Versions />
        </Section>
        <Section id="quality" title="Measured, not promised" intro="Write questions, mark where the answers are, and compare configurations on your own documents. These are ours.">
          <Measures />
        </Section>
        <Section id="privacy" title="It stays with you">
          <Privacy />
        </Section>
        <Section id="install" title="Four lines to start">
          <Install />
        </Section>
      </main>
      <footer className="sheet flex flex-wrap items-center justify-between gap-6 border-t py-10 text-muted">
        <span className="flex items-center gap-3">
          <Logo className="size-6" />
          Archive, Apache 2.0
        </span>
        <span className="flex gap-6">
          <a href={SOURCE} className="hover:text-ink">
            Source
          </a>
          <a href={`${SOURCE}/blob/main/SECURITY.md`} className="hover:text-ink">
            Security
          </a>
          <Link href="/register" className="hover:text-ink">
            Create an account
          </Link>
        </span>
      </footer>
    </div>
  );
}
