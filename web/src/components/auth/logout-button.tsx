"use client";

import { useState } from "react";

import { Button } from "@/components/ui/button";
import { reloadTo } from "@/lib/navigation";

export function LogoutButton() {
  const [state, setState] = useState<"idle" | "pending" | "failed">("idle");

  async function logOut() {
    setState("pending");
    const response = await fetch("/api/auth/logout", { method: "POST" }).catch(() => null);
    if (response?.ok) reloadTo("/login");
    else setState("failed");
  }

  return (
    <div className="flex items-center gap-3">
      {state === "failed" && (
        <p role="alert" className="text-sm text-destructive">
          Couldn&apos;t log out. Try again.
        </p>
      )}
      <Button variant="outline" onClick={logOut} disabled={state === "pending"}>
        Log out
      </Button>
    </div>
  );
}
