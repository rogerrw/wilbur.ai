"use client";

import { MenuIcon } from "lucide-react";
import Link from "next/link";
import { useState, type ReactNode } from "react";

import { Button } from "@/components/ui/button";
import { Sheet, SheetContent, SheetTitle, SheetTrigger } from "@/components/ui/sheet";
import { Wordmark } from "@/components/wordmark";
import type { Chat } from "@/lib/chats";
import { cn } from "@/lib/utils";

import { ChatNav } from "./chat-nav";
import { ReplyProvider } from "./replies";

type Props = { chats: Chat[]; email: string; children: ReactNode };

/** The chat list beside the page, or behind a menu button on small screens. */
export function AppShell({ chats, email, children }: Props) {
  const [menuOpen, setMenuOpen] = useState(false);

  return (
    <div className="flex h-dvh flex-col md:flex-row">
      <aside className="hidden w-72 shrink-0 flex-col border-r border-sidebar-border bg-sidebar text-sidebar-foreground md:flex">
        <HomeLink className="mx-3 my-3 self-start" />
        <ChatNav chats={chats} email={email} />
      </aside>
      <header className="flex items-center gap-1 border-b px-2 py-1.5 md:hidden">
        <Sheet open={menuOpen} onOpenChange={setMenuOpen}>
          <SheetTrigger
            render={<Button variant="ghost" className="size-11" aria-label="Open chats" />}
          >
            <MenuIcon className="size-5" aria-hidden="true" />
          </SheetTrigger>
          <SheetContent
            side="left"
            className="gap-0 bg-sidebar text-sidebar-foreground data-[side=left]:w-[min(20rem,85vw)]"
          >
            <SheetTitle className="px-5 py-4">Chats</SheetTitle>
            <ChatNav chats={chats} email={email} onNavigate={() => setMenuOpen(false)} />
          </SheetContent>
        </Sheet>
        <HomeLink />
      </header>
      <div className="flex min-h-0 min-w-0 flex-1 flex-col overflow-y-auto">
        <ReplyProvider>{children}</ReplyProvider>
      </div>
    </div>
  );
}

function HomeLink({ className }: { className?: string }) {
  return (
    <Link
      href="/"
      className={cn(
        "flex rounded-lg px-2 py-1 outline-none focus-visible:ring-3 focus-visible:ring-ring/50",
        className,
      )}
    >
      <Wordmark className="text-primary" />
    </Link>
  );
}
