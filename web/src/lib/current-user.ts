import "server-only";

import { cache } from "react";

import { apiGet } from "@/lib/api";

export type User = { id: string; email: string };

/** The signed-in user, checked with the API on every request, or null. */
export const getCurrentUser = cache(async (): Promise<User | null> => {
  const response = await apiGet("/auth/me");
  if (!response) return null;
  if (!response.ok) throw new Error(`Could not check sign-in: HTTP ${response.status}`);
  const { id, email } = (await response.json()) as User;
  return { id, email };
});
