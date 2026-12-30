import { NewChat } from "@/components/chat/new-chat";
import { SignedOut } from "@/components/chat/signed-out";
import { getCurrentUser } from "@/lib/current-user";

export const instant = false;

export default async function HomePage() {
  if (!(await getCurrentUser())) return <SignedOut />;

  return (
    <main className="m-auto w-full max-w-2xl px-4 py-16 text-center">
      <h1 className="text-2xl font-semibold tracking-tight">Where are you going?</h1>
      <p className="mx-auto mt-2 mb-8 max-w-md text-balance text-muted-foreground">
        Wilbur can help you plan a trip. It can&apos;t search for or book flights yet.
      </p>
      <NewChat />
    </main>
  );
}
