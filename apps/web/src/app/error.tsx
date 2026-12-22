"use client";

import { Failure } from "@/components/ui/panel";

export default function ErrorPage({ reset }: { error: Error; reset: () => void }) {
  return (
    <main className="mx-auto max-w-md px-6 py-24">
      <Failure message="Something went wrong while drawing this page." onRetry={reset} />
    </main>
  );
}
