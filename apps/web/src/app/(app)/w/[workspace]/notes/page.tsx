import type { Metadata } from "next";
import { Notes } from "@/components/app/notes";

export const metadata: Metadata = { title: "Notes" };

export default function Page() {
  return <Notes />;
}
