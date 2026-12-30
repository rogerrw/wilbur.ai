import type { Metadata } from "next";
import { notFound } from "next/navigation";

import { Composer } from "@/components/chat/composer";
import { MessageList } from "@/components/chat/message-list";
import { SignedOut } from "@/components/chat/signed-out";
import { getChat } from "@/lib/chat-data";
import { chatTitle } from "@/lib/chats";

export const instant = false;

export async function generateMetadata({ params }: PageProps<"/chats/[id]">): Promise<Metadata> {
  const chat = await getChat((await params).id);
  return { title: typeof chat === "string" ? "Chat" : chatTitle(chat) };
}

export default async function ChatPage({ params }: PageProps<"/chats/[id]">) {
  const chat = await getChat((await params).id);
  if (chat === "signed-out") return <SignedOut />;
  if (chat === "not-found") notFound();

  return (
    <main className="flex min-h-0 flex-1 flex-col">
      <h1 className="truncate border-b px-6 py-4 font-medium max-md:sr-only">{chatTitle(chat)}</h1>
      <MessageList messages={chat.messages} />
      <Composer />
    </main>
  );
}
