import type { Metadata } from "next";
import { ChatPage } from "@/components/app/chat-page";

export const metadata: Metadata = { title: "Chat" };

export default function Page() {
  return <ChatPage />;
}
