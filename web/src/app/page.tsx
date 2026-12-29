import { redirect } from "next/navigation";

import { LogoutButton } from "@/components/auth/logout-button";
import { Wordmark } from "@/components/wordmark";
import { getCurrentUser } from "@/lib/current-user";

export const instant = false;

export default async function HomePage() {
  const user = await getCurrentUser();
  if (!user) redirect("/login");

  return (
    <>
      <header className="flex items-center justify-between gap-4 border-b px-6 py-3">
        <Wordmark className="text-primary" />
        <LogoutButton />
      </header>
      <main className="m-auto max-w-md px-6 py-16 text-center">
        <h1 className="text-2xl font-semibold tracking-tight">You&apos;re signed in</h1>
        <p className="mt-2 text-muted-foreground">
          Signed in as {user.email}. Your chats will appear here.
        </p>
      </main>
    </>
  );
}
