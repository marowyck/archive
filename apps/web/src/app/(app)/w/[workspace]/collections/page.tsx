import type { Metadata } from "next";
import { Collections } from "@/components/app/collections";

export const metadata: Metadata = { title: "Collections" };

export default function Page() {
  return <Collections />;
}
