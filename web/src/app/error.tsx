"use client";

import { Button } from "@/components/ui/button";

export default function ErrorPage({ retry }: { error: unknown; retry: () => void }) {
  return (
    <main className="m-auto max-w-md px-6 py-16 text-center">
      <h1 className="text-2xl font-semibold tracking-tight">Wilbur isn&apos;t responding</h1>
      <p className="mt-2 mb-6 text-muted-foreground">
        Your account is fine. Try again in a moment.
      </p>
      <Button onClick={() => retry()}>Try again</Button>
    </main>
  );
}
