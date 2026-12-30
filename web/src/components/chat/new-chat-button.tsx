"use client";

import { PlusIcon } from "lucide-react";
import { useRouter } from "next/navigation";
import { useTransition, useState, type Ref } from "react";

import { Button } from "@/components/ui/button";
import type { Chat } from "@/lib/chats";
import { reloadTo } from "@/lib/navigation";

type Props = { className?: string; onCreated?: () => void; ref?: Ref<HTMLButtonElement> };

export function NewChatButton({ className, onCreated, ref }: Props) {
  const router = useRouter();
  const [pending, startTransition] = useTransition();
  const [failed, setFailed] = useState(false);

  function start() {
    setFailed(false);
    startTransition(async () => {
      const response = await fetch("/api/chats", { method: "POST" }).catch(() => null);
      if (response?.status === 401) return reloadTo("/login");
      if (!response?.ok) return setFailed(true);
      const chat = (await response.json()) as Chat;
      startTransition(() => {
        router.push(`/chats/${chat.id}`);
        router.refresh();
      });
      onCreated?.();
    });
  }

  return (
    <>
      <Button ref={ref} onClick={start} disabled={pending} className={className}>
        <PlusIcon aria-hidden="true" />
        New chat
      </Button>
      {failed && (
        <p role="alert" className="mt-2 text-sm text-destructive">
          Couldn&apos;t start a chat. Try again in a moment.
        </p>
      )}
    </>
  );
}
