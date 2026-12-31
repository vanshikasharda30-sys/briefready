"use client";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { Button, Field, Notice, PageHeader } from "@/components/ui";
import { api, messageOf, useApi } from "@/lib/api";
import type { AIStatus, Project, User } from "@/lib/types";

const SAMPLE = "I need a premium e-commerce website for my clothing brand. It should look modern and be ready as soon as possible.";

export default function NewProject() {
  const router = useRouter();
  const { data: ai } = useApi<AIStatus>("/ai/status");
  const { data: user } = useApi<User>("/auth/me");
  const [form, setForm] = useState({ name: "", client_name: "", message: "" });
  const [consent, setConsent] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const canUseLive = ai?.live_available && !user?.is_demo;
  const set = (k: keyof typeof form) => (e: { target: { value: string } }) => setForm((f) => ({ ...f, [k]: e.target.value }));
  const submit = async (e: React.FormEvent) => {
    e.preventDefault(); setBusy(true); setError("");
    try { const p = await api<Project>("POST", "/projects", { ...form, ai_consent: consent }); router.push(`/projects/${p.id}/requirements`); }
    catch (err) { setError(messageOf(err)); setBusy(false); }
  };
  return (
    <div className="max-w-2xl">
      <PageHeader title="New project">Paste the message exactly as the client wrote it. Every requirement will point back to these words.</PageHeader>
      <form onSubmit={submit} className="card space-y-5 p-6">
        {error && <Notice tone="error">{error}</Notice>}
        <div className="grid gap-5 sm:grid-cols-2">
          <Field label="Project name">{(id) => <input id={id} required maxLength={160} value={form.name} onChange={set("name")} className="field" placeholder="Clothing store website" />}</Field>
          <Field label="Client name (optional)">{(id) => <input id={id} maxLength={160} value={form.client_name} onChange={set("client_name")} className="field" />}</Field>
        </div>
        <Field label="Original client message" hint={<span className="flex flex-wrap justify-between gap-2"><button type="button" className="font-medium text-ink underline underline-offset-4" onClick={() => setForm((f) => ({ ...f, message: SAMPLE, name: f.name || "Sample clothing store" }))}>Use a sample message</button><span className="tabular-nums">{form.message.length} / 12000</span></span>}>
          {(id) => <textarea id={id} required minLength={10} maxLength={12000} rows={9} value={form.message} onChange={set("message")} className="field leading-7" />}
        </Field>
        <div className="rounded-lg bg-paper px-4 py-3 text-sm">
          {canUseLive ? (
            <label className="flex items-start gap-3"><input type="checkbox" checked={consent} onChange={(e) => setConsent(e.target.checked)} className="mt-1 size-4" /><span><span className="font-medium">Use live AI ({ai.model})</span><span className="block text-muted">This project’s text will be sent to {ai.provider} for processing. Leave this off to use the built-in rule engine, which keeps everything on this server.</span></span></label>
          ) : (
            <p className="text-muted">{user?.is_demo ? "The demo uses" : "Live AI is not set up on this server, so this uses"} the built-in rule engine. It works from fixed rules, results are labelled that way, and nothing leaves this server.</p>
          )}
        </div>
        <Button type="submit" busy={busy}>{busy ? "Reading the message" : "Analyse message"}</Button>
      </form>
    </div>
  );
}
