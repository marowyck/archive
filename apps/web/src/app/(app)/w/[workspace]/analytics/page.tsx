import type { Metadata } from "next";
import { AnalyticsPage } from "@/components/app/analytics-page";

export const metadata: Metadata = { title: "Analytics" };

export default function Page() {
  return <AnalyticsPage />;
}
