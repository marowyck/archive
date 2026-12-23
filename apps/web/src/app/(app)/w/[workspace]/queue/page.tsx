import type { Metadata } from "next";
import { Queue } from "@/components/app/queue";

export const metadata: Metadata = { title: "Processing" };

export default function Page() {
  return <Queue />;
}
