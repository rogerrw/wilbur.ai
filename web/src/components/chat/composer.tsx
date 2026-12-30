"use client";

import { ArrowUpIcon } from "lucide-react";
import { useState, type FormEvent, type KeyboardEvent } from "react";

import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";

const MAX_LENGTH = 4000;

type Props = {
  /** Resolves with null once the message is accepted, or with the reason it wasn't. */
  onSend: (text: string) => Promise<string | null>;
  /** A reply is being written. The user can draft the next message but not send it. */
  busy?: boolean;
};

export function Composer({ onSend, busy = false }: Props) {
  const [text, setText] = useState("");
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const message = text.trim();
  const canSend = message !== "" && !busy && !sending;

  async function send() {
    if (!canSend) return;
    setText("");
    setError(null);
    setSending(true);
    const refusal = await onSend(message);
    setSending(false);
    if (refusal) {
      setError(refusal);
      // Give the text back, ahead of anything typed since.
      setText((newer) => (newer ? `${message}\n${newer}` : message));
    }
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    void send();
  }

  function sendOnEnter(event: KeyboardEvent) {
    // While composing, Enter picks a character, for example in Japanese.
    if (event.key !== "Enter" || event.shiftKey || event.nativeEvent.isComposing) return;
    event.preventDefault();
    void send();
  }

  return (
    <form onSubmit={submit} className="mx-auto grid w-full max-w-2xl gap-3 text-left">
      {error && (
        <Alert variant="destructive">
          <AlertDescription>{error}</AlertDescription>
        </Alert>
      )}
      <div className="flex items-end gap-2 rounded-2xl border border-input bg-background p-2 focus-within:border-ring focus-within:ring-3 focus-within:ring-ring/50 dark:bg-input/30">
        <textarea
          aria-label="Message"
          placeholder="Tell Wilbur about your trip"
          rows={1}
          maxLength={MAX_LENGTH}
          autoFocus
          value={text}
          onChange={(event) => setText(event.target.value)}
          onKeyDown={sendOnEnter}
          className="field-sizing-content max-h-48 min-h-9 min-w-0 flex-1 resize-none bg-transparent px-2 py-1.5 outline-none placeholder:text-muted-foreground"
        />
        <Button
          type="submit"
          size="icon-lg"
          className="rounded-xl"
          aria-label="Send"
          disabled={!canSend}
        >
          <ArrowUpIcon aria-hidden="true" />
        </Button>
      </div>
    </form>
  );
}
