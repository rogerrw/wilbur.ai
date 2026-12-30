"use client";

import { Trash2Icon } from "lucide-react";
import { useParams, useRouter } from "next/navigation";
import { useRef, useState, type RefObject } from "react";

import { Alert, AlertDescription } from "@/components/ui/alert";
import {
  AlertDialog,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
  AlertDialogTrigger,
} from "@/components/ui/alert-dialog";
import { Button } from "@/components/ui/button";
import { chatTitle, type Chat } from "@/lib/chats";
import { reloadTo } from "@/lib/navigation";

type Props = {
  chat: Chat;
  className?: string;
  /** Where focus goes once this chat, and this button, are gone. */
  focusAfter: RefObject<HTMLElement | null>;
  onNavigate?: () => void;
};

export function DeleteChatButton({ chat, className, focusAfter, onNavigate }: Props) {
  const router = useRouter();
  const { id: openChatId } = useParams();
  const [open, setOpen] = useState(false);
  const [state, setState] = useState<"idle" | "pending" | "failed">("idle");
  const deleted = useRef(false);

  function changeOpen(next: boolean) {
    if (state === "pending") return;
    setOpen(next);
    if (next) setState("idle");
  }

  async function deleteChat() {
    setState("pending");
    const response = await fetch(`/api/chats/${chat.id}`, { method: "DELETE" }).catch(() => null);
    if (response?.status === 401) return reloadTo("/login");
    // A 404 means it is already gone, for example deleted in another tab.
    if (!response?.ok && response?.status !== 404) return setState("failed");
    deleted.current = true;
    setState("idle");
    setOpen(false);
    if (chat.id === openChatId) {
      router.push("/");
      onNavigate?.();
    }
    router.refresh();
  }

  return (
    <AlertDialog open={open} onOpenChange={changeOpen}>
      <AlertDialogTrigger
        className={className}
        render={<Button variant="ghost" size="icon-lg" aria-label={`Delete ${chatTitle(chat)}`} />}
      >
        <Trash2Icon aria-hidden="true" />
      </AlertDialogTrigger>
      <AlertDialogContent finalFocus={() => (deleted.current ? focusAfter.current : true)}>
        <AlertDialogHeader>
          <AlertDialogTitle>Delete this chat?</AlertDialogTitle>
          <AlertDialogDescription className="min-w-0 wrap-anywhere">
            “{chatTitle(chat)}” and its messages will be deleted. This can&apos;t be undone.
          </AlertDialogDescription>
        </AlertDialogHeader>
        {state === "failed" && (
          <Alert variant="destructive">
            <AlertDescription>Couldn&apos;t delete this chat. Try again in a moment.</AlertDescription>
          </Alert>
        )}
        <AlertDialogFooter>
          <AlertDialogCancel disabled={state === "pending"} className="h-10">
            Cancel
          </AlertDialogCancel>
          <Button
            variant="destructive"
            className="h-10 bg-destructive text-background hover:bg-destructive/90 dark:bg-destructive dark:hover:bg-destructive/90"
            onClick={deleteChat}
            disabled={state === "pending"}
          >
            {state === "pending" ? "Deleting…" : "Delete chat"}
          </Button>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  );
}
