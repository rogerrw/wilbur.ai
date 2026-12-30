"use client";

import { useRouter } from "next/navigation";

import type { Chat } from "@/lib/chats";
import { reloadTo } from "@/lib/navigation";

import { Composer } from "./composer";
import { describeRefusal, useReplies } from "./replies";

/** A blank chat. Nothing is created until its first message is sent. */
export function NewChat() {
  const router = useRouter();
  const { send } = useReplies();

  async function start(text: string) {
    const response = await fetch("/api/chats", { method: "POST" }).catch(() => null);
    if (response?.status === 401) reloadTo("/login");
    if (!response?.ok) return describeRefusal(response);
    const chat = (await response.json()) as Chat;
    const refusal = await send(chat.id, [], text);
    if (refusal) {
      // Don't leave an empty chat in the list.
      await fetch(`/api/chats/${chat.id}`, { method: "DELETE" }).catch(() => null);
      return refusal;
    }
    router.push(`/chats/${chat.id}`);
    return null;
  }

  return <Composer onSend={start} />;
}
