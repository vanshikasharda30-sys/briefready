"use client";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { Button, Dialog, Field, Loaded, Notice, PageHeader, useAction } from "@/components/ui";
import { api, clearCache, useApi } from "@/lib/api";
import { when } from "@/lib/format";
import type { AIStatus, Dashboard, Project, User } from "@/lib/types";

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return <section className="grid gap-x-10 gap-y-4 border-t border-line py-7 md:grid-cols-[13rem_minmax(0,1fr)]"><h2 className="text-lg">{title}</h2><div className="max-w-lg space-y-4">{children}</div></section>;
}

export default function SettingsPage() {
  const router = useRouter();
  const { data: user, error, mutate } = useApi<User>("/auth/me");
  const { data: ai } = useApi<AIStatus>("/ai/status");
  const { data: dash, mutate: reload } = useApi<Dashboard>("/dashboard");
  const [name, setName] = useState<string | null>(null);
  const [pw, setPw] = useState({ current_password: "", new_password: "" });
  const [removing, setRemoving] = useState<Project | "account" | null>(null);
  const [password, setPassword] = useState("");
  const { busy, error: failed, run, clear } = useAction();
  const remove = (e: React.FormEvent) => {
    e.preventDefault();
    run("delete", async () => {
      if (removing === "account") { await api("DELETE", "/auth/me", { password }); await clearCache(); router.push("/"); }
      else { await api("DELETE", `/projects/${removing!.id}`); await reload(); setRemoving(null); }
    }, removing === "account" ? undefined : "Project deleted");
  };
  const ask = (what: Project | "account") => { clear(); setPassword(""); setRemoving(what); };
  return (
    <>
      <PageHeader title="Settings" />
      <Loaded data={user} error={error} retry={() => mutate()}>{(u) => (
        <>
          <Section title="Profile">
            {u.is_demo && <Notice>This is a temporary demo workspace. It is deleted {u.expires_at && `on ${when(u.expires_at)}`}. Create an account to keep your work.</Notice>}
            <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); run("name", async () => { await api("PATCH", "/auth/me", { name: name ?? u.name }); await mutate(); setName(null); }, "Name saved"); }}>
              <Field label="Name">{(id) => <input id={id} required maxLength={120} value={name ?? u.name} onChange={(e) => setName(e.target.value)} className="field" />}</Field>
              {!u.is_demo && <p className="text-sm text-muted">Signed in as {u.email}</p>}
              <Button type="submit" busy={busy === "name"} disabled={name === null || !name.trim() || name === u.name}>Save name</Button>
            </form>
          </Section>
          {!u.is_demo && <Section title="Password">
            <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); run("pw", async () => { await api("POST", "/auth/password", pw); setPw({ current_password: "", new_password: "" }); }, "Password changed. Other devices were signed out."); }}>
              <Field label="Current password">{(id) => <input id={id} type="password" required autoComplete="current-password" value={pw.current_password} onChange={(e) => setPw({ ...pw, current_password: e.target.value })} className="field" />}</Field>
              <Field label="New password" hint="At least 10 characters.">{(id) => <input id={id} type="password" required minLength={10} autoComplete="new-password" value={pw.new_password} onChange={(e) => setPw({ ...pw, new_password: e.target.value })} className="field" />}</Field>
              <Button type="submit" busy={busy === "pw"}>Change password</Button>
            </form>
          </Section>}
          <Section title="AI and your data">
            <p>{ai?.live_available ? `Live AI is available through ${ai.provider} (${ai.model}).` : "Live AI is not set up on this server. Every result comes from the built-in rule engine and is labelled that way."}</p>
            <p className="text-sm text-muted">With live AI on for a project, its client messages, recorded answers, requirements and practice conversations are sent to OpenAI for processing. With it off, that text stays on this server. Impact detection never depends on AI.</p>
            {ai?.live_available && !u.is_demo && dash?.projects.map((p) => <label key={p.id} className="flex items-center gap-3 text-sm"><input type="checkbox" className="size-4" checked={p.ai_consent} disabled={!!busy} onChange={(e) => run(p.id, async () => { await api("PATCH", `/projects/${p.id}`, { ai_consent: e.target.checked }); await reload(); }, "Saved")} />Use live AI for {p.name}</label>)}
          </Section>
          <Section title="Delete projects">
            {!dash?.projects.length ? <p className="text-muted">You have no projects.</p> : <ul className="card divide-y divide-line">{dash.projects.map((p) => <li key={p.id} className="flex items-center justify-between gap-4 px-4 py-3"><span>{p.name}</span><Button small variant="danger" onClick={() => ask(p)} aria-label={`Delete ${p.name}`}>Delete</Button></li>)}</ul>}
          </Section>
          <Section title="Delete account"><p className="text-muted">Removes your account and every project in it. This cannot be undone.</p><Button variant="danger" onClick={() => ask("account")}>{u.is_demo ? "Delete demo workspace" : "Delete account"}</Button></Section>
          <Dialog title={removing === "account" ? "Delete everything?" : "Delete this project?"} open={!!removing} onClose={() => setRemoving(null)}>
            <form className="space-y-4" onSubmit={remove}>
              {failed && <Notice tone="error">{failed}</Notice>}
              <p>{removing === "account" ? "Your account and all projects will be deleted for good." : <><span className="font-medium">{removing?.name}</span> and its requirements, answers, map and history will be deleted for good.</>}</p>
              {removing === "account" && !u.is_demo && <Field label="Your password">{(id) => <input id={id} type="password" required autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} className="field" />}</Field>}
              <div className="flex gap-2"><Button type="submit" variant="danger" busy={busy === "delete"}>{removing === "account" ? "Delete everything" : "Delete project"}</Button><Button variant="ghost" onClick={() => setRemoving(null)}>Keep it</Button></div>
            </form>
          </Dialog>
        </>
      )}</Loaded>
    </>
  );
}
