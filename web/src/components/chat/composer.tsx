import { ArrowUpIcon } from "lucide-react";
import { useId } from "react";

import { Button } from "@/components/ui/button";

/** Disabled until the API can answer messages. */
export function Composer() {
  // Pages stay in the document after you leave them, so a fixed ID would repeat.
  const noteId = useId();

  return (
    <div className="px-4 pb-4">
      <div className="mx-auto max-w-2xl">
        <div className="flex items-end gap-2 rounded-2xl border border-input bg-muted p-2">
          <textarea
            aria-label="Message"
            aria-describedby={noteId}
            rows={1}
            disabled
            className="min-h-9 min-w-0 flex-1 cursor-not-allowed resize-none bg-transparent px-2 py-1.5"
          />
          <Button size="icon-lg" className="rounded-xl" aria-label="Send" disabled>
            <ArrowUpIcon aria-hidden="true" />
          </Button>
        </div>
        <p id={noteId} className="mt-2 text-center text-sm text-balance text-muted-foreground">
          You can&apos;t send messages yet. That part is still being built.
        </p>
      </div>
    </div>
  );
}
