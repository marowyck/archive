"use client";

import type { PDFDocumentProxy } from "pdfjs-dist";
import { useEffect, useRef, useState } from "react";
import { api } from "@/lib/api";
import { boxesOn, type Span } from "@/lib/documents";
import type { Block, Version } from "@/lib/types";
import { useWorkspace } from "@/lib/workspace";
import { Button } from "../ui/button";
import { Input } from "../ui/field";
import { Failure, Loading } from "../ui/panel";

interface OriginalProps {
  version: Version;
  blocks: Block[];
  span: Span | null;
}

/** The file itself. Formats that a browser cannot show safely are offered as a download. */
export function Original(props: OriginalProps) {
  if (props.version.kind === "pdf") return <Pdf {...props} />;
  if (props.version.kind === "image") return <Picture {...props} />;
  return (
    <div className="py-16 text-center text-muted">
      <p>This format cannot be shown here. Download it, or read the extracted text.</p>
    </div>
  );
}

function useLink(version: string) {
  const { api: path } = useWorkspace();
  const [link, setLink] = useState<{ url?: string; error?: string }>({});
  useEffect(() => {
    let current = true;
    api.post<{ url: string }>(`${path}/versions/${version}/link`).then(
      ({ url }) => current && setLink({ url }),
      (error: Error) => current && setLink({ error: error.message }),
    );
    return () => {
      current = false;
    };
  }, [path, version]);
  return link;
}

function Highlights({ boxes }: { boxes: [number, number, number, number][] }) {
  return boxes.map(([x0, top, x1, bottom], i) => (
    <span
      key={i}
      data-highlight
      className="pointer-events-none absolute border-b-2 border-apricot bg-apricot/35 mix-blend-multiply"
      style={{ left: `${x0 * 100}%`, top: `${top * 100}%`, width: `${(x1 - x0) * 100}%`, height: `${(bottom - top) * 100}%` }}
    />
  ));
}

function Picture({ version, blocks, span }: OriginalProps) {
  const { url, error } = useLink(version.id);
  if (error) return <Failure message={error} />;
  if (!url) return <Loading label="Opening the image" />;
  return (
    <div className="relative mx-auto w-fit">
      {/* eslint-disable-next-line @next/next/no-img-element -- a private file behind a link that expires */}
      <img src={url} alt={version.filename} className="max-h-[80dvh] max-w-full" />
      <Highlights boxes={boxesOn(1, blocks, span)} />
    </div>
  );
}

function Pdf({ version, blocks, span }: OriginalProps) {
  const { url, error } = useLink(version.id);
  const [pdf, setPdf] = useState<PDFDocumentProxy | null>(null);
  const [problem, setProblem] = useState("");
  const container = useRef<HTMLDivElement>(null);
  const [page, setPage] = useState(1);
  const cited = span ? blocks.flatMap((b) => (b.start < span.end && b.end > span.start ? b.lines.filter((l) => l.end > span.start - b.start && l.start < span.end - b.start) : []))[0]?.page : undefined;

  useEffect(() => {
    if (!url) return;
    let stop = () => {};
    let cancelled = false;
    void (async () => {
      const library = await import("pdfjs-dist");
      library.GlobalWorkerOptions.workerSrc = new URL("pdfjs-dist/build/pdf.worker.min.mjs", import.meta.url).toString();
      if (cancelled) return;
      const task = library.getDocument({ url, cMapUrl: "/pdfjs/cmaps/", standardFontDataUrl: "/pdfjs/standard_fonts/", wasmUrl: "/pdfjs/wasm/", iccUrl: "/pdfjs/iccs/" });
      stop = () => void task.destroy();
      try {
        const opened = await task.promise;
        if (!cancelled) setPdf(opened);
      } catch {
        if (!cancelled) setProblem("This PDF could not be opened here. The extracted text is still available.");
      }
    })();
    return () => {
      cancelled = true;
      stop();
    };
  }, [url]);

  function go(number: number) {
    container.current?.querySelector(`[data-page="${number}"]`)?.scrollIntoView({ block: "start" });
  }

  useEffect(() => {
    if (pdf && cited) go(cited);
  }, [pdf, cited]);

  if (error || problem) return <Failure message={error ?? problem} />;
  if (!pdf) return <Loading label="Opening the PDF" />;
  return (
    <div>
      <form
        className="sticky top-14 z-10 mb-3 flex items-center gap-2 border-b bg-ground py-2 text-xs lg:top-0"
        onSubmit={(event) => {
          event.preventDefault();
          go(Number(new FormData(event.currentTarget).get("page")));
        }}
      >
        <label htmlFor="page">Page</label>
        <Input key={page} id="page" name="page" type="number" min={1} max={pdf.numPages} defaultValue={page} className="w-20" />
        <span className="text-muted">of {pdf.numPages}</span>
        <Button size="sm" type="submit">
          Go
        </Button>
      </form>
      <div ref={container} className="space-y-4">
        {Array.from({ length: pdf.numPages }, (_, i) => (
          <PdfPage key={i} pdf={pdf} number={i + 1} boxes={boxesOn(i + 1, blocks, span)} onVisible={setPage} />
        ))}
      </div>
    </div>
  );
}

/** Drawn only while it is near the screen, so long documents stay light. */
function PdfPage({ pdf, number, boxes, onVisible }: { pdf: PDFDocumentProxy; number: number; boxes: [number, number, number, number][]; onVisible: (page: number) => void }) {
  const holder = useRef<HTMLDivElement>(null);
  const canvas = useRef<HTMLCanvasElement>(null);
  const [near, setNear] = useState(false);
  const [ratio, setRatio] = useState(1.414);

  useEffect(() => {
    const element = holder.current;
    if (!element) return;
    const close = new IntersectionObserver(([entry]) => setNear(entry.isIntersecting), { rootMargin: "1200px" });
    const middle = new IntersectionObserver(([entry]) => entry.isIntersecting && onVisible(number), { rootMargin: "-45% 0px -45% 0px" });
    close.observe(element);
    middle.observe(element);
    return () => {
      close.disconnect();
      middle.disconnect();
    };
  }, [number, onVisible]);

  useEffect(() => {
    const target = canvas.current;
    if (!near || !target) return;
    let cancelled = false;
    let stop = () => {};
    void pdf.getPage(number).then((page) => {
      if (cancelled) return;
      const natural = page.getViewport({ scale: 1 });
      setRatio(natural.height / natural.width);
      const width = target.parentElement?.clientWidth ?? 800;
      const viewport = page.getViewport({ scale: (width / natural.width) * Math.min(window.devicePixelRatio || 1, 2) });
      target.width = viewport.width;
      target.height = viewport.height;
      const task = page.render({ canvas: target, viewport });
      stop = () => task.cancel();
      task.promise.catch(() => undefined); // cancelled when it scrolls away
    });
    return () => {
      cancelled = true;
      stop();
      target.width = 0;
      target.height = 0;
    };
  }, [near, number, pdf]);

  return (
    <div ref={holder} data-page={number} className="relative scroll-mt-28 bg-white lg:scroll-mt-14" style={{ aspectRatio: `1 / ${ratio}` }}>
      <canvas ref={canvas} role="img" aria-label={`Page ${number}`} className="absolute inset-0 size-full" />
      <Highlights boxes={boxes} />
    </div>
  );
}
