import "server-only";

import { cache } from "react";

import { apiGet } from "@/lib/api";
import type { Chat, ChatWithMessages } from "@/lib/chats";

const CHAT_ID = /^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i;

/** The user's chats, latest activity first, or null when nobody is signed in. */
export const getChats = cache(async (): Promise<Chat[] | null> => {
  const response = await apiGet("/chats");
  if (!response) return null;
  if (!response.ok) throw new Error(`Could not list chats: HTTP ${response.status}`);
  return (await response.json()) as Chat[];
});

/** One chat with its messages, or the reason there is nothing to show. */
export const getChat = cache(
  async (id: string): Promise<ChatWithMessages | "not-found" | "signed-out"> => {
    // The ID comes from the address bar, so check it before using it in an API path.
    if (!CHAT_ID.test(id)) return "not-found";
    const response = await apiGet(`/chats/${id}`);
    if (!response) return "signed-out";
    if (response.status === 404) return "not-found";
    return (await response.json()) as ChatWithMessages;
  },
);
