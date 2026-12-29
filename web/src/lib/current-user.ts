import "server-only";

import { cookies } from "next/headers";
import { cache } from "react";

const API_URL = process.env.API_URL ?? "http://127.0.0.1:8010";
const SESSION_COOKIE = "wilbur_session";

export type User = { id: string; email: string };

/** The signed-in user, checked with the API on every request, or null. */
export const getCurrentUser = cache(async (): Promise<User | null> => {
  const session = (await cookies()).get(SESSION_COOKIE);
  if (!session) return null;
  const response = await fetch(`${API_URL}/auth/me`, {
    headers: { Cookie: `${SESSION_COOKIE}=${session.value}` },
    cache: "no-store",
    signal: AbortSignal.timeout(10_000),
  });
  if (response.status === 401) return null;
  if (!response.ok) throw new Error(`Could not check sign-in: HTTP ${response.status}`);
  const { id, email } = (await response.json()) as User;
  return { id, email };
});
