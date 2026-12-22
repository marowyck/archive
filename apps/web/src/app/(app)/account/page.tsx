import type { Metadata } from "next";
import { AccountSettings } from "@/components/app/account";

export const metadata: Metadata = { title: "Account" };

export default function Page() {
  return <AccountSettings />;
}
