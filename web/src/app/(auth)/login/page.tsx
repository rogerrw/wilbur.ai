import type { Metadata } from "next";
import Link from "next/link";

import { AuthForm } from "@/components/auth/auth-form";

export const metadata: Metadata = { title: "Log in" };

export default function LoginPage() {
  return (
    <>
      <h1 className="text-2xl font-semibold tracking-tight">Log in to Wilbur</h1>
      <p className="mt-2 mb-8 text-muted-foreground">
        New here?{" "}
        <Link href="/register" className="font-medium text-primary underline underline-offset-4">
          Create an account
        </Link>
      </p>
      <AuthForm mode="login" />
    </>
  );
}
