import type { Message, MessagePart } from "@/lib/chats";
import { cn } from "@/lib/utils";

/** The API can add part types before this app knows them. Those are left out. */
function isTextPart(part: MessagePart): part is { type: "text"; text: string } {
  return part.type === "text" && typeof part.text === "string";
}

type Props = {
  messages: Message[];
  /** The text so far of a reply being written, or null. */
  reply?: string | null;
};

export function MessageList({ messages, reply = null }: Props) {
  if (messages.length === 0 && reply === null) {
    return (
      <div className="m-auto max-w-sm px-6 py-10 text-center">
        <h2 className="text-xl font-semibold tracking-tight">No messages yet</h2>
        <p className="mt-2 text-muted-foreground">
          Tell Wilbur about your trip to get started.
        </p>
      </div>
    );
  }

  return (
    // Reversing the column makes the browser start at the newest message and stay there.
    <div
      role="region"
      aria-label="Messages"
      tabIndex={0}
      className="flex min-h-0 flex-1 flex-col-reverse overflow-y-auto px-4 outline-none focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:ring-inset"
    >
      <ol className="mx-auto mb-auto grid w-full max-w-2xl gap-6 py-8">
        {messages.map((message, index) => (
          <MessageItem key={index} message={message} />
        ))}
        {reply !== null && (
          <li className="grid min-w-0 gap-3 leading-relaxed">
            {reply && (
              <p className="whitespace-pre-wrap wrap-anywhere">
                <span className="sr-only">Wilbur: </span>
                {reply}
              </p>
            )}
            <p role="status" className="text-sm text-muted-foreground motion-safe:animate-pulse">
              Wilbur is writing…
            </p>
          </li>
        )}
      </ol>
    </div>
  );
}

function MessageItem({ message }: { message: Message }) {
  const parts = message.parts.filter(isTextPart);
  if (parts.length === 0) return null;
  const isUser = message.role === "user";

  return (
    <li
      className={cn(
        "grid min-w-0 gap-3 leading-relaxed",
        isUser &&
          "max-w-[85%] justify-self-end rounded-2xl rounded-br-md bg-primary/10 px-4 py-2.5",
      )}
    >
      <span className="sr-only">{isUser ? "You: " : "Wilbur: "}</span>
      {parts.map((part, index) => (
        <p key={index} className="whitespace-pre-wrap wrap-anywhere">
          {part.text}
        </p>
      ))}
      {message.incomplete && (
        <p className="text-sm text-muted-foreground">This reply was cut short.</p>
      )}
    </li>
  );
}
