import "server-only";

import { cookies } from "next/headers";

const API_URL = process.env.API_URL ?? "http://127.0.0.1:8010";
const SESSION_COOKIE = "wilbur_session";

/** Read from the API as the signed-in user. Returns null when nobody is signed in. */
export async function apiGet(path: string): Promise<Response | null> {
  const session = (await cookies()).get(SESSION_COOKIE);
  if (!session) return null;
  const response = await fetch(`${API_URL}${path}`, {
    headers: { Cookie: `${SESSION_COOKIE}=${session.value}` },
    cache: "no-store",
    signal: AbortSignal.timeout(10_000),
  });
  if (response.status === 401) return null;
  if (!response.ok && response.status !== 404) {
    throw new Error(`The API answered HTTP ${response.status}`);
  }
  return response;
}
