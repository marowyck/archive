import Link from "next/link";
import { Empty } from "@/components/ui/panel";
import { Button } from "@/components/ui/button";

export default function NotFound() {
  return (
    <main className="grid min-h-dvh place-items-center">
      <Empty title="This page does not exist">
        <p>The address may be wrong, or the page may have moved.</p>
        <Button asChild>
          <Link href="/">Go to the start page</Link>
        </Button>
      </Empty>
    </main>
  );
}
