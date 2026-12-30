"use client";

import { useRouter } from "next/navigation";
import { createContext, use, useState, type ReactNode } from "react";

import type { Message } from "@/lib/chats";
import { UNAVAILABLE } from "@/lib/errors";
import { readEvents } from "@/lib/event-stream";
import { reloadTo } from "@/lib/navigation";

const INTERRUPTED = "The reply was interrupted. Send another message to carry on.";

/** What this browser knows about a chat it has sent to, which can be ahead of the saved chat. */
export type LiveChat = {
  messages: Message[];
  /** The text so far of a reply being written, or null. */
  reply: string | null;
  error: string | null;
};

type Replies = {
  live: Record<string, LiveChat>;
  /**
   * Send a message, given the ones before it. Resolves once it is accepted, with null, or
   * refused, with the reason. An accepted reply carries on by itself.
   */
  send: (chatId: string, previous: Message[], text: string) => Promise<string | null>;
};

const RepliesContext = createContext<Replies | null>(null);

export function useReplies(): Replies {
  const replies = use(RepliesContext);
  if (!replies) throw new Error("useReplies must be used within a ReplyProvider");
  return replies;
}

function textMessage(role: Message["role"], text: string, incomplete = false): Message {
  return {
    role,
    parts: [{ type: "text", text }],
    created_at: new Date().toISOString(),
    incomplete,
  };
}

/** Why a request was refused, in words for the user. */
export async function describeRefusal(response: Response | null): Promise<string> {
  if (!response || response.status >= 500) return UNAVAILABLE;
  const body = (await response.json().catch(() => null)) as { detail?: unknown } | null;
  return typeof body?.detail === "string" ? body.detail : "That message couldn't be sent.";
}

/** Holds replies above the pages, so they keep going while the user looks at another chat. */
export function ReplyProvider({ children }: { children: ReactNode }) {
  const router = useRouter();
  const [live, setLive] = useState<Record<string, LiveChat>>({});

  async function send(chatId: string, previous: Message[], text: string) {
    const update = (chat: LiveChat) => setLive((all) => ({ ...all, [chatId]: chat }));

    setLive((all) => (all[chatId] ? { ...all, [chatId]: { ...all[chatId], error: null } } : all));
    const response = await fetch(`/api/chats/${chatId}/messages`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text }),
    }).catch(() => null);
    if (response?.status === 401) reloadTo("/login");
    if (!response?.ok || !response.body) return describeRefusal(response);

    const messages = [...previous, textMessage("user", text)];
    update({ messages, reply: "", error: null });
    // The first message sets the title, and any message moves the chat up the list.
    router.refresh();
    void receive(response.body, messages, update);
    return null;
  }

  async function receive(
    body: ReadableStream<Uint8Array>,
    messages: Message[],
    update: (chat: LiveChat) => void,
  ) {
    let reply = "";
    let error = INTERRUPTED;
    try {
      for await (const { event, data } of readEvents(body)) {
        if (event === "delta") {
          reply += (JSON.parse(data) as { text: string }).text;
          update({ messages, reply, error: null });
        } else if (event === "done") {
          const { message } = JSON.parse(data) as { message: Message };
          update({ messages: [...messages, message], reply: null, error: null });
          router.refresh();
          return;
        } else if (event === "error") {
          error = (JSON.parse(data) as { detail: string }).detail;
          break;
        }
      }
    } catch {
      // The connection dropped. Handled below, like a stream that just ends.
    }
    const partial = reply.trim() ? [textMessage("assistant", reply, true)] : [];
    update({ messages: [...messages, ...partial], reply: null, error });
    router.refresh();
  }

  return <RepliesContext value={{ live, send }}>{children}</RepliesContext>;
}
