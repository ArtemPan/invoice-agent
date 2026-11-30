import type { Metadata } from "next";

import { ChatScreen } from "@/features/chat/chat-screen";

export const metadata: Metadata = { title: "Ask" };

export default function AskPage() {
  return <ChatScreen />;
}
