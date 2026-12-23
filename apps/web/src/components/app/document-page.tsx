"use client";

import Link from "next/link";
import { useParams, useRouter, useSearchParams } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { toast } from "sonner";
import useSWRInfinite from "swr/infinite";
import { api, follow, query, refresh, useApi } from "@/lib/api";
import { ACCEPT, fileSize, isWorking, KIND_NAMES, parseSpan } from "@/lib/documents";
import type { Answer, Block, DetailedDocument, DetailedVersion, LanguageModel, Page } from "@/lib/types";
import { cn, formatDate, formatNumber, label } from "@/lib/utils";
import { useWorkspace } from "@/lib/workspace";
import { KindIcon } from "../micro/kind-icon";
import { StepStrip } from "../micro/step-strip";
import { Button } from "../ui/button";
import { ConfirmDialog, Dialog } from "../ui/dialog";
import { Field, FormError, Input } from "../ui/field";
import { Failure, Loading, Panel } from "../ui/panel";
import { useAction } from "../ui/use-action";
import { Blocks } from "./blocks";
import { Changes } from "./changes";
import { Original } from "./original";
import { Passages } from "./passages";
import { ProcessingError, Steps } from "./queue";
import { Related } from "./related";
import { StatusText } from "./status";

const BATCH = 400;
const TABS: Record<string, string> = { original: "Original", text: "Extracted text", passages: "Passages", changes: "Changes" };

/** Every block of a version, in parts, because a long book has thousands. */
function useBlocks(path: string, ready: boolean) {
  const parts = useSWRInfinite<Page<Block>>(
    (index, previous: Page<Block> | null) => {
      if (!ready || (previous && previous.items.length < BATCH)) return null;
      return `${path}/blocks${query({ limit: BATCH, after: index === 0 ? -1 : previous?.items.at(-1)?.position })}`;
    },
    api.get,
    { revalidateFirstPage: false, revalidateOnFocus: false },
  );
  const { data, size, setSize } = parts;
  const blocks = data?.flatMap((part) => part.items) ?? [];
  const more = data !== undefined && blocks.length < data[0].total && data.length === size;
  useEffect(() => {
    if (more) void setSize(size + 1);
  }, [more, size, setSize]);
  return { blocks, loaded: data !== undefined && blocks.length >= data[0].total, error: parts.error as Error | undefined };
}

export function DocumentPage() {
  const { document: id } = useParams<{ document: string }>();
  const { api: path, page } = useWorkspace();
  const params = useSearchParams();
  const router = useRouter();
  const document = useApi<DetailedDocument>(`${path}/documents/${id}`, { refreshInterval: (data) => (isWorking(data?.versions[0]?.status) ? 1500 : 0) });
  const versions = document.data?.versions ?? [];
  const wanted = params.get("version") ?? document.data?.current_id ?? versions[0]?.id;
  const version = versions.find((v) => v.id === wanted);
  const span = parseSpan(params.get("at"));
  const hasOriginal = version?.kind === "pdf" || version?.kind === "image";
  const comparable = versions.some((v) => v.id !== version?.id && v.status === "completed");
  const asked = params.get("view");
  const tab = asked && (asked !== "changes" || comparable) ? asked : hasOriginal ? "original" : "text";
  const { blocks, loaded, error } = useBlocks(`${path}/versions/${version?.id}`, version?.status === "completed");

  if (document.error) return <Failure message={document.error.message} />;
  if (!document.data) return <Loading />;
  if (!version) return <Failure message="This version no longer exists." />;

  const go = (changes: Record<string, string>) => router.replace(query({ ...Object.fromEntries(params), ...changes }), { scroll: false });

  return (
    <>
      <Header document={document.data} version={version} />
      <div className="grid grid-cols-1 gap-8 xl:grid-cols-[minmax(0,1fr)_20rem]">
        <div className="min-w-0">
          {version.status === "failed" && <ProcessingError version={version} />}
          {isWorking(version.status) && (
            <div className="grid place-items-center gap-4 border py-20">
              <StepStrip steps={version.steps} />
              <StatusText status={version.status} />
            </div>
          )}
          {version.status === "completed" && (
            <>
              <div role="tablist" aria-label="View" className="mb-4 flex gap-1 border-b">
                {[...(hasOriginal ? ["original"] : []), "text", "passages", ...(comparable ? ["changes"] : [])].map((name) => (
                  <button
                    key={name}
                    type="button"
                    role="tab"
                    aria-selected={tab === name}
                    onClick={() => go({ view: name })}
                    className={cn("-mb-px border-b-2 px-3 py-2", tab === name ? "border-lavender" : "border-transparent text-muted hover:text-ink")}
                  >
                    {TABS[name]}
                  </button>
                ))}
              </div>
              {error && <Failure message={error.message} />}
              {!loaded && !error && (tab === "original" || tab === "text") && <Loading />}
              {loaded && tab === "original" && <Original key={version.id} version={version} blocks={blocks} span={span} />}
              {tab === "passages" && <Passages version={version} />}
              {tab === "changes" && <Changes version={version} versions={versions} from={params.get("from")} onFrom={(from) => go({ from })} />}
              {loaded && tab === "text" && <Blocks blocks={blocks} kind={version.kind} span={span} />}
            </>
          )}
        </div>
        <aside className="space-y-6">
          <Details document={document.data} version={version} />
          <Panel title="Versions" flush>
            <ul className="divide-y text-xs">
              {versions.map((v) => (
                <li key={v.id}>
                  <Link href={`${page}/documents/${id}?version=${v.id}`} aria-current={v.id === version.id || undefined} className={cn("flex items-center justify-between gap-3 px-4 py-2.5 hover:bg-raised", v.id === version.id && "bg-raised")}>
                    <span>
                      Version {v.number}
                      <span className="block text-[11px] text-muted">{formatDate(v.created_at)}</span>
                    </span>
                    <StatusText status={v.status} />
                  </Link>
                </li>
              ))}
            </ul>
          </Panel>
          {document.data.current_id && <Related id={document.data.id} />}
          <Processing version={version} />
        </aside>
      </div>
    </>
  );
}

function Header({ document, version }: { document: DetailedDocument; version: DetailedVersion }) {
  const { api: path, page, canEdit } = useWorkspace();
  const router = useRouter();
  const file = useRef<HTMLInputElement>(null);
  const [editing, setEditing] = useState(false);
  const [removing, setRemoving] = useState(false);
  const [summarising, setSummarising] = useState(false);
  const model = useApi<LanguageModel>(`${path}/model`).data;
  const failed = (problem: unknown) => toast.error((problem as Error).message);

  async function download() {
    try {
      const { url } = await api.post<{ url: string }>(`${path}/versions/${version.id}/link`);
      window.location.assign(url);
    } catch (problem) {
      failed(problem);
    }
  }

  /** The summary is written on the server, so the conversation can open as soon as it starts. */
  async function summarise() {
    setSummarising(true);
    await follow(`${path}/documents/${document.id}/summary`, undefined, (name, data) => {
      if (name === "start") router.push(`${page}/chat?c=${(data as Answer).conversation_id}`);
    }).catch(failed);
    await refresh(`${path}/conversations`);
    setSummarising(false);
  }

  async function newVersion(content?: File) {
    try {
      const body = new FormData();
      if (content) body.append("file", content);
      await api.post(`${path}/documents/${document.id}/${content ? "upload" : "refresh"}`, content ? body : undefined);
      await refresh(path);
      router.replace(`${page}/documents/${document.id}`);
    } catch (problem) {
      failed(problem);
    }
  }

  return (
    <header className="mb-8 flex flex-wrap items-start gap-5">
      <KindIcon kind={document.kind} className="mt-1 h-14 w-12" />
      <div className="min-w-0 flex-1 basis-72">
        <h1 className="reading break-words text-3xl font-medium leading-tight sm:text-4xl">{document.title}</h1>
        <p className="mt-2 text-muted">
          {[document.author, document.published].filter(Boolean).join(", ")}
          {document.url && (
            <a href={document.url} target="_blank" rel="noreferrer noopener" className="ml-3 underline underline-offset-4 first:ml-0">
              {new URL(document.url).hostname}
            </a>
          )}
        </p>
      </div>
      <div className="flex flex-wrap gap-2">
        {model?.provider && document.current_id && (
          <>
            <Button variant="primary" asChild>
              <Link href={`${page}/chat?document=${document.id}`}>Ask about it</Link>
            </Button>
            <Button busy={summarising} onClick={summarise}>
              Summarise
            </Button>
          </>
        )}
        {version.digest && <Button onClick={download}>Download</Button>}
        {canEdit && document.source === "note" && (
          <Button asChild>
            <Link href={`${page}/notes/${document.id}`}>Edit note</Link>
          </Button>
        )}
        {canEdit && document.source === "upload" && <Button onClick={() => file.current?.click()}>New version</Button>}
        {canEdit && document.source === "web" && <Button onClick={() => newVersion()}>Fetch again</Button>}
        {canEdit && <Button onClick={() => setEditing(true)}>Edit details</Button>}
        {canEdit && (
          <Button variant="danger" onClick={() => setRemoving(true)}>
            Delete
          </Button>
        )}
        <input
          ref={file}
          type="file"
          accept={ACCEPT}
          aria-label="New version file"
          tabIndex={-1}
          className="sr-only"
          onChange={(e) => {
            if (e.target.files?.[0]) void newVersion(e.target.files[0]);
            e.target.value = "";
          }}
        />
      </div>
      {editing && <DetailsDialog document={document} onClose={() => setEditing(false)} />}
      <ConfirmDialog
        open={removing}
        onOpenChange={setRemoving}
        title="Delete this document?"
        description="The file, its text and every version are deleted for everyone in the workspace."
        action="Delete document"
        onConfirm={async () => {
          await api.delete(`${path}/documents/${document.id}`);
          router.replace(`${page}/library`);
          await refresh(path);
        }}
      />
    </header>
  );
}

function DetailsDialog({ document, onClose }: { document: DetailedDocument; onClose: () => void }) {
  const { api: path } = useWorkspace();
  const save = useAction(async (form: FormData) => {
    const text = (name: string) => String(form.get(name));
    const tags = text("tags").split(",").map((t) => t.trim()).filter(Boolean);
    await api.patch(`${path}/documents/${document.id}`, { title: text("title"), author: text("author"), category: text("category"), published: text("published"), tags });
    await refresh(path);
    onClose();
  });
  return (
    <Dialog open onOpenChange={onClose} title="Edit details">
      <form
        className="space-y-4"
        onSubmit={(event) => {
          event.preventDefault();
          void save.run(new FormData(event.currentTarget));
        }}
      >
        <FormError message={save.error} />
        <Field label="Title">{(props) => <Input name="title" required maxLength={300} defaultValue={document.title} {...props} />}</Field>
        <Field label="Author">{(props) => <Input name="author" maxLength={300} defaultValue={document.author} {...props} />}</Field>
        <Field label="Publication date">{(props) => <Input name="published" type="date" defaultValue={document.published} {...props} />}</Field>
        <Field label="Category">{(props) => <Input name="category" maxLength={60} defaultValue={document.category} {...props} />}</Field>
        <Field label="Tags" hint="Separate them with commas">
          {(props) => <Input name="tags" defaultValue={document.tags.join(", ")} {...props} />}
        </Field>
        <Button type="submit" variant="primary" busy={save.busy}>
          Save details
        </Button>
      </form>
    </Dialog>
  );
}

function Details({ document, version }: { document: DetailedDocument; version: DetailedVersion }) {
  const { page } = useWorkspace();
  const languages = new Intl.DisplayNames("en", { type: "language" });
  const rows: [string, React.ReactNode][] = [
    ["Format", KIND_NAMES[version.kind]],
    ["File", version.filename],
    ["Size", version.size ? fileSize(version.size) : "n/a"],
    [version.kind === "pptx" ? "Slides" : "Pages", formatNumber(version.pages)],
    ["Words", formatNumber(version.words)],
    ["Language", version.language ? languages.of(version.language) : "n/a"],
  ];
  if (document.category) rows.push(["Category", document.category]);
  if (document.collections.length > 0)
    rows.push([
      "Collections",
      document.collections.map((c) => (
        <Link key={c.id} href={`${page}/library?collection=${c.id}`} className="block underline underline-offset-4">
          {c.name}
        </Link>
      )),
    ]);
  if (document.tags.length > 0)
    rows.push([
      "Tags",
      document.tags.map((tag) => (
        <Link key={tag} href={`${page}/library${query({ tag })}`} className="mr-2 text-lavender hover:underline">
          #{tag}
        </Link>
      )),
    ]);
  for (const name of ["doi", "isbn"]) {
    const found = version.details[name];
    if (Array.isArray(found)) rows.push([`${name.toUpperCase()} in the text`, found.slice(0, 5).join(", ")]);
  }
  return (
    <Panel title="Details">
      <dl className="grid grid-cols-[6.5rem_minmax(0,1fr)] gap-x-3 gap-y-2 text-xs">
        {rows.map(([name, value]) => (
          <div key={name} className="contents">
            <dt className="text-muted">{name}</dt>
            <dd className="break-words">{value}</dd>
          </div>
        ))}
      </dl>
    </Panel>
  );
}

function Processing({ version }: { version: DetailedVersion }) {
  const { api: path, canEdit } = useWorkspace();
  const again = useAction(async () => {
    await api.post(`${path}/versions/${version.id}/reprocess`);
    await refresh(path);
  });
  return (
    <Panel title="Processing" aside={version.engine && `Engine ${version.engine}`}>
      <StepStrip steps={version.steps} className="mb-4" />
      <Steps steps={version.steps} />
      {version.warnings.map((warning) => (
        <p key={warning} className="mb-2 border-l-2 border-edge pl-3 text-xs text-muted">
          {label(warning)}
        </p>
      ))}
      <FormError message={again.error} />
      {canEdit && version.digest && !isWorking(version.status) && (
        <Button size="sm" busy={again.busy} onClick={() => again.run()}>
          Process again
        </Button>
      )}
    </Panel>
  );
}
