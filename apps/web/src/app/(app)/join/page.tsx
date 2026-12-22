import type { Metadata } from "next";
import { Join } from "@/components/app/join";

export const metadata: Metadata = { title: "Join a workspace" };

export default function Page() {
  return <Join />;
}
