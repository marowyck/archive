import type { Metadata } from "next";
import { WorkspaceSettings } from "@/components/app/workspace-settings";

export const metadata: Metadata = { title: "Workspace settings" };

export default function Page() {
  return <WorkspaceSettings />;
}
