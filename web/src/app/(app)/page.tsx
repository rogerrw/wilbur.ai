import { NewChatButton } from "@/components/chat/new-chat-button";
import { SignedOut } from "@/components/chat/signed-out";
import { getChats } from "@/lib/chat-data";

export const instant = false;

export default async function HomePage() {
  const chats = await getChats();
  if (!chats) return <SignedOut />;

  return (
    <main className="m-auto w-full max-w-sm px-6 py-16 text-center">
      <h1 className="text-2xl font-semibold tracking-tight">
        {chats.length ? "Choose a chat" : "Start your first chat"}
      </h1>
      <p className="mt-2 mb-6 text-muted-foreground">
        {chats.length ? "Open one from the list, or start a new one." : "Use one chat for each trip."}
      </p>
      <NewChatButton className="h-11 px-5" />
    </main>
  );
}
