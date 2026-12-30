"use client";

import { PlusIcon } from "lucide-react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useRef } from "react";

import { LogoutButton } from "@/components/auth/logout-button";
import { buttonVariants } from "@/components/ui/button";
import { chatTitle, type Chat } from "@/lib/chats";
import { cn } from "@/lib/utils";

import { DeleteChatButton } from "./delete-chat-button";

type Props = {
  chats: Chat[];
  email: string;
  /** Called when a different page opens, so that a menu can close. */
  onNavigate?: () => void;
};

export function ChatNav({ chats, email, onNavigate }: Props) {
  const { id: openChatId } = useParams();
  const newChatRef = useRef<HTMLAnchorElement>(null);

  return (
    <>
      <nav aria-label="Chats" className="flex min-h-0 flex-1 flex-col">
        <div className="px-3 pb-3">
          <Link
            ref={newChatRef}
            href="/"
            onClick={onNavigate}
            className={cn(buttonVariants(), "h-10 w-full")}
          >
            <PlusIcon aria-hidden="true" />
            New chat
          </Link>
        </div>
        {chats.length === 0 ? (
          <p className="px-5 py-2 text-sm text-muted-foreground">No chats yet</p>
        ) : (
          <ul className="grid min-h-0 flex-1 auto-rows-max gap-0.5 overflow-y-auto px-3 py-1">
            {chats.map((chat) => {
              const isOpen = chat.id === openChatId;
              return (
                <li
                  key={chat.id}
                  className={cn(
                    "group flex min-w-0 items-center rounded-lg hover:bg-sidebar-accent",
                    isOpen && "bg-sidebar-accent font-medium",
                  )}
                >
                  <Link
                    href={`/chats/${chat.id}`}
                    aria-current={isOpen ? "page" : undefined}
                    onClick={onNavigate}
                    className="min-w-0 flex-1 truncate rounded-lg px-3 py-2.5 text-sm outline-none focus-visible:ring-3 focus-visible:ring-ring/50"
                  >
                    {chatTitle(chat)}
                  </Link>
                  <DeleteChatButton
                    chat={chat}
                    focusAfter={newChatRef}
                    onNavigate={onNavigate}
                    className={cn(
                      "text-muted-foreground",
                      // With a mouse, show it only on the row in use. Touch screens can't hover.
                      !isOpen &&
                        "pointer-fine:opacity-0 pointer-fine:group-focus-within:opacity-100 pointer-fine:group-hover:opacity-100",
                    )}
                  />
                </li>
              );
            })}
          </ul>
        )}
      </nav>
      <div className="flex flex-wrap items-center justify-between gap-2 border-t border-sidebar-border px-3 py-3">
        <p className="min-w-0 flex-1 truncate px-2 text-sm text-muted-foreground" title={email}>
          {email}
        </p>
        <LogoutButton />
      </div>
    </>
  );
}
