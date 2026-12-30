import Link from "next/link";

import { buttonVariants } from "@/components/ui/button";
import { cn } from "@/lib/utils";

export default function ChatNotFound() {
  return (
    <main className="m-auto max-w-sm px-6 py-16 text-center">
      <h1 className="text-2xl font-semibold tracking-tight">Chat not found</h1>
      <p className="mt-2 mb-6 text-muted-foreground">It may have been deleted.</p>
      <Link href="/" className={cn(buttonVariants({ variant: "outline" }), "h-11 px-5")}>
        Back to your chats
      </Link>
    </main>
  );
}
