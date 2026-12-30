"use client";

import { useEffect } from "react";

import { reloadTo } from "@/lib/navigation";

/** The session ended while the app was open. Leave, dropping everything in memory. */
export function SignedOut() {
  useEffect(() => reloadTo("/login"), []);
  return null;
}
