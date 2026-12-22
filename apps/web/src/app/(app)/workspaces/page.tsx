import type { Metadata } from "next";
import { Workspaces } from "@/components/app/workspaces";

export const metadata: Metadata = { title: "Workspaces" };

export default function Page() {
  return <Workspaces />;
}
