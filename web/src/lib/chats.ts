export type Chat = {
  id: string;
  title: string | null;
  created_at: string;
  updated_at: string;
};

/** Text for now. Flight tables and booking cards will become new types. */
export type MessagePart = { type: string; [field: string]: unknown };

export type Message = {
  role: "user" | "assistant";
  parts: MessagePart[];
  created_at: string;
  /** A reply that was cut short. */
  incomplete?: boolean;
};

export type ChatWithMessages = Chat & { messages: Message[] };

export function chatTitle(chat: Chat) {
  return chat.title ?? "New chat";
}
