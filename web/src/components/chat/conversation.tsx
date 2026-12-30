"use client";

import { Alert, AlertDescription } from "@/components/ui/alert";
import type { Message } from "@/lib/chats";

import { Composer } from "./composer";
import { MessageList } from "./message-list";
import { useReplies } from "./replies";

/** `messages` are the saved ones. They fall behind for a moment while a reply arrives. */
export function Conversation({ chatId, messages }: { chatId: string; messages: Message[] }) {
  const { live, send } = useReplies();
  const chat = live[chatId];
  const writing = chat !== undefined && chat.reply !== null;
  const shown = chat && (writing || chat.messages.length > messages.length) ? chat.messages : messages;

  return (
    <>
      <MessageList messages={shown} reply={chat?.reply} />
      {chat?.error && (
        <div className="px-4 pb-3">
          <Alert variant="destructive" className="mx-auto max-w-2xl">
            <AlertDescription>{chat.error}</AlertDescription>
          </Alert>
        </div>
      )}
      <div className="px-4 pb-4">
        <Composer busy={writing} onSend={(text) => send(chatId, shown, text)} />
      </div>
    </>
  );
}
