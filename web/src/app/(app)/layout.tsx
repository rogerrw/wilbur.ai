import { redirect } from "next/navigation";

import { AppShell } from "@/components/chat/app-shell";
import { getChats } from "@/lib/chat-data";
import { getCurrentUser } from "@/lib/current-user";

// Wait for the sign-in check, so signed-out visitors never see these pages.
export const instant = false;

export default async function AppLayout({ children }: LayoutProps<"/">) {
  const [user, chats] = await Promise.all([getCurrentUser(), getChats()]);
  if (!user || !chats) redirect("/login");

  return (
    <AppShell chats={chats} email={user.email}>
      {children}
    </AppShell>
  );
}
