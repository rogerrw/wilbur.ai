"use client";

import { useState, type FormEvent } from "react";

import { Alert, AlertDescription } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { reloadTo } from "@/lib/navigation";

export type AuthMode = "login" | "register";

const MIN_PASSWORD_LENGTH = 12;
const PASSWORD_RULE = "Check your password. It needs 12 to 128 characters.";
const UNAVAILABLE = "Wilbur isn't responding. Try again in a moment.";

const ACTIONS = {
  login: { label: "Log in", pending: "Logging in…" },
  register: { label: "Create account", pending: "Creating account…" },
};

type ApiError = { detail?: string | { loc?: string[] }[] };

async function describeFailure(response: Response): Promise<string> {
  if (response.status >= 500) return UNAVAILABLE;
  if (response.status === 429) {
    const minutes = Math.ceil(Number(response.headers.get("Retry-After") ?? 60) / 60);
    return `Too many failed logins. Try again in ${minutes} ${minutes === 1 ? "minute" : "minutes"}.`;
  }
  const { detail } = (await response.json()) as ApiError;
  if (typeof detail === "string") return detail;
  return detail?.some((field) => field.loc?.includes("email"))
    ? "Check your email address. It doesn't look complete."
    : PASSWORD_RULE;
}

export function AuthForm({ mode }: { mode: AuthMode }) {
  const [error, setError] = useState<string | null>(null);
  const [pending, setPending] = useState(false);
  const isNew = mode === "register";

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (pending) return;
    const fields = new FormData(event.currentTarget);
    if (isNew && String(fields.get("password")).length < MIN_PASSWORD_LENGTH) {
      setError(PASSWORD_RULE);
      return;
    }
    setPending(true);
    setError(null);
    try {
      const response = await fetch(`/api/auth/${mode}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email: fields.get("email"), password: fields.get("password") }),
      });
      if (response.ok) {
        // Stay pending while the app loads.
        reloadTo("/");
        return;
      }
      setError(await describeFailure(response));
    } catch {
      setError(UNAVAILABLE);
    }
    setPending(false);
  }

  return (
    // Without "post", submitting before this code loads would put the password in the URL.
    <form method="post" onSubmit={submit} className="grid gap-5">
      {error && (
        <Alert variant="destructive">
          <AlertDescription>{error}</AlertDescription>
        </Alert>
      )}
      <div className="grid gap-2">
        <Label htmlFor="email">Email</Label>
        <Input
          id="email"
          name="email"
          type="email"
          autoComplete="username"
          maxLength={254}
          required
          className="h-11"
        />
      </div>
      <div className="grid gap-2">
        <Label htmlFor="password">Password</Label>
        <Input
          id="password"
          name="password"
          type="password"
          autoComplete={isNew ? "new-password" : "current-password"}
          aria-describedby={isNew ? "password-hint" : undefined}
          minLength={isNew ? MIN_PASSWORD_LENGTH : undefined}
          maxLength={128}
          required
          className="h-11"
        />
        {isNew && (
          <p id="password-hint" className="text-sm text-muted-foreground">
            Use at least {MIN_PASSWORD_LENGTH} characters.
          </p>
        )}
      </div>
      <Button type="submit" disabled={pending} className="h-11">
        {pending ? ACTIONS[mode].pending : ACTIONS[mode].label}
      </Button>
    </form>
  );
}
