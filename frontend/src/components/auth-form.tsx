"use client";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { api, clearCache, messageOf } from "@/lib/api";
import { DemoButton } from "./demo-button";
import { Logo } from "./logo";
import { Button, Field, Notice } from "./ui";

export function AuthForm({ mode }: { mode: "login" | "signup" }) {
  const signup = mode === "signup";
  const router = useRouter();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const submit = async (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    const values = Object.fromEntries(new FormData(e.currentTarget));
    setBusy(true); setError("");
    try {
      await api("POST", `/auth/${mode}`, values);
      await clearCache();
      router.push(signup ? "/projects/new" : "/dashboard");
    } catch (err) { setError(messageOf(err)); setBusy(false); }
  };
  return (
    <main className="mx-auto flex min-h-dvh max-w-sm flex-col justify-center px-5 py-10">
      <Link href="/" className="mb-8 self-start" aria-label="BriefReady home"><Logo /></Link>
      <h1 className="text-2xl">{signup ? "Create your account" : "Sign in"}</h1>
      <form onSubmit={submit} className="mt-6 space-y-4">
        {error && <Notice tone="error">{error}</Notice>}
        {signup && <Field label="Your name">{(id) => <input id={id} name="name" required maxLength={120} autoComplete="name" className="field" />}</Field>}
        <Field label="Email">{(id) => <input id={id} name="email" type="email" required autoComplete="email" className="field" />}</Field>
        <Field label="Password" hint={signup ? "At least 10 characters." : undefined}>{(id) => <input id={id} name="password" type="password" required minLength={signup ? 10 : 1} autoComplete={signup ? "new-password" : "current-password"} className="field" />}</Field>
        <Button type="submit" busy={busy} className="w-full">{signup ? "Create account" : "Sign in"}</Button>
      </form>
      <p className="mt-4 text-sm text-muted">{signup ? "Already have an account? " : "New to BriefReady? "}<Link className="font-medium text-ink underline underline-offset-4" href={signup ? "/login" : "/signup"}>{signup ? "Sign in" : "Create an account"}</Link></p>
      <div className="mt-8 border-t border-line pt-6"><p className="mb-3 text-sm text-muted">Just looking? The demo opens with sample projects.</p><DemoButton variant="outline" /></div>
    </main>
  );
}
