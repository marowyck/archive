import Link from "next/link";
import { query } from "@/lib/api";
import type { Quoted } from "@/lib/types";
import { useWorkspace } from "@/lib/workspace";
import { KindIcon } from "../micro/kind-icon";

/** Words of a document. They open the document in the same place. */
export function Quote({ item, long }: { item: Quoted; long?: boolean }) {
  const { page } = useWorkspace();
  return (
    <Link href={`${page}/documents/${item.document_id}${query({ version: item.version_id, at: `${item.start}-${item.end}` })}`} className="group block border-l-2 border-apricot py-0.5 pl-3">
      <span className={`reading block break-words text-[15px] leading-snug group-hover:underline ${long ? "line-clamp-6" : ""}`}>{item.quote}</span>
      <span className="mt-1 flex items-center gap-1.5 text-[11px] text-muted">
        <KindIcon kind={item.document_kind} className="size-3.5" />
        <span className="truncate">{item.title}</span>
        {item.page && <span className="shrink-0">page {item.page}</span>}
      </span>
    </Link>
  );
}
