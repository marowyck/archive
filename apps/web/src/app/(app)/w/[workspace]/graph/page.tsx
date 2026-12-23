import type { Metadata } from "next";
import { GraphPage } from "@/components/app/graph-page";

export const metadata: Metadata = { title: "Graph" };

export default function Page() {
  return <GraphPage />;
}
