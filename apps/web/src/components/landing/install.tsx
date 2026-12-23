"use client";

import { Check, Copy } from "lucide-react";
import { toast } from "sonner";
import { useState } from "react";
import { Button } from "../ui/button";

const COMMANDS = `git clone https://github.com/marowyck/archive
cd archive
./scripts/setup.sh
docker compose up --build`;

export function Install() {
  const [copied, setCopied] = useState(false);
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(COMMANDS);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      toast.error("The browser did not allow copying. Select the text instead.");
    }
  };
  return (
    <div className="grid border lg:grid-cols-[1.4fr_1fr]">
      <div className="min-w-0 border-b lg:border-b-0 lg:border-r">
        <div className="flex items-center justify-between border-b px-5 py-2.5 text-[11px] text-muted">
          Docker with Compose 2.24 or newer, on x86-64
          <Button size="sm" variant="quiet" onClick={copy}>
            {copied ? <Check /> : <Copy />}
            {copied ? "Copied" : "Copy"}
          </Button>
        </div>
        <pre tabIndex={0} aria-label="Commands to install" className="overflow-x-auto p-5 leading-8 sm:p-8 sm:text-base">
          {COMMANDS}
        </pre>
      </div>
      <div className="grid content-center gap-5 p-6 sm:p-10">
        <p className="reading text-muted">Then open localhost:3000 and create an account. The code is open, under Apache 2.0.</p>
        <Button asChild className="justify-self-start">
          <a href="https://github.com/marowyck/archive#documentation">Read the documentation</a>
        </Button>
      </div>
    </div>
  );
}
