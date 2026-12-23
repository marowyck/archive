import type { Metadata } from "next";
import { NoteEditor } from "@/components/app/note-editor";

export const metadata: Metadata = { title: "Note" };

export default function Page() {
  return <NoteEditor />;
}
