import Link from "next/link";
import { Title } from "@/components/landing/title";
import { CatalogueCard } from "@/components/micro/catalogue-card";
import { Logo } from "@/components/micro/marks";
import { Button } from "@/components/ui/button";

export default function LandingPage() {
  return (
    <div className="grain">
      <header className="sheet flex h-16 items-center justify-between">
        <Link href="/" className="flex items-center gap-3">
          <Logo className="size-7" />
          <span className="dot text-xl leading-none">Archive</span>
        </Link>
        <Link href="/login" className="underline-offset-4 hover:underline">
          Sign in
        </Link>
      </header>
      <main className="sheet grid min-h-[calc(100dvh-4rem)] content-center gap-12 border-t py-16 lg:grid-cols-[1.4fr_1fr]">
        <div>
          <Title />
          <p className="reading mt-8 max-w-xl text-muted">A place for the documents you work with. Archive is in development, and this page grows with it.</p>
          <div className="mt-8 flex flex-wrap gap-3">
            <Button asChild variant="primary" size="lg">
              <Link href="/register">Create an account</Link>
            </Button>
            <Button asChild size="lg">
              <a href="https://github.com/marowyck/archive">View source</a>
            </Button>
          </div>
        </div>
        <CatalogueCard className="w-full max-w-lg self-center justify-self-end" />
      </main>
    </div>
  );
}
