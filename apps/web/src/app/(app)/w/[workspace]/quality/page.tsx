import type { Metadata } from "next";
import { QualityPage } from "@/components/app/quality-page";

export const metadata: Metadata = { title: "Quality" };

export default function Page() {
  return <QualityPage />;
}
