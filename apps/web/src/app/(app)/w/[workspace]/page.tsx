import type { Metadata } from "next";
import { WorkspaceOverview } from "@/components/app/workspace-overview";

export const metadata: Metadata = { title: "Overview" };

export default function Page() {
  return <WorkspaceOverview />;
}
