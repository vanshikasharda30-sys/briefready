"use client";
import Link from "next/link";
import { useState } from "react";
import { AnswerDialog, CHANNELS } from "@/components/answer-dialog";
import { useProjectId } from "@/components/shell";
import { Button, Empty, Field, Loaded, Notice, PageHeader, Quote, Sample, useAction } from "@/components/ui";
import { api, refreshProject, useApi } from "@/lib/api";
import { plural, when } from "@/lib/format";
import type { Absorbed, ClientResponse, Requirement } from "@/lib/types";

export default function AnswersPage() {
  const id = useProjectId();
  const { data, error, mutate } = useApi<ClientResponse[]>(`/projects/${id}/responses`);
  const { data: reqs } = useApi<Requirement[]>(`/projects/${id}/requirements`);
  const [open, setOpen] = useState<Requirement | "general" | null>(null);
  const [text, setText] = useState("");
  const [result, setResult] = useState<Absorbed | null>(null);
  const { busy, error: failed, run } = useAction();
  const waiting = reqs?.filter((r) => r.category !== "confirmed" && r.approval_status === "pending") ?? [];
  const send = (e: React.FormEvent) => {
    e.preventDefault(); setResult(null);
    run("message", async () => { setResult((await api<{ result: Absorbed }>("POST", `/projects/${id}/messages`, { text })).result); setText(""); await refreshProject(id); });
  };
  return (
    <>
      <PageHeader title="Client answers" actions={<Button onClick={() => setOpen("general")}>Record an answer</Button>}>What your real client told you. Simulator replies are not accepted here.</PageHeader>
      <div className="grid items-start gap-8 lg:grid-cols-[1.5fr_1fr]">
        <section>
          <h2 className="mb-3 text-lg">Recorded answers</h2>
          <Loaded data={data} error={error} retry={() => mutate()}>{(rows) => rows.length === 0 ? <Empty title="No answers yet" action={<Button onClick={() => setOpen("general")}>Record an answer</Button>}>After you speak to the client, record what they said. Clear answers turn open items into confirmed ones.</Empty> : (
            <ul className="card divide-y divide-line">{rows.map((r) => { const req = reqs?.find((x) => x.id === r.requirement_id); return (
              <li key={r.id} className="px-5 py-4">
                {r.question && <p className="text-sm text-muted">{r.question}</p>}
                <p className="mt-1"><Quote>{r.answer}</Quote></p>
                <p className="mt-2 flex flex-wrap items-center gap-2 text-xs text-muted">{r.is_sample && <Sample />}{CHANNELS[r.channel]}, {when(r.created_at)}{req && <Link href={`/projects/${id}/requirements#${req.id}`} className="text-ink underline underline-offset-4">{req.ref} {req.title}</Link>}</p>
              </li>); })}</ul>
          )}</Loaded>
        </section>
        <div className="space-y-8">
          <section>
            <h2 className="mb-3 text-lg">Still waiting for an answer</h2>
            {waiting.length === 0 ? <p className="text-muted">Every open item has an answer.</p> : (
              <ul className="card divide-y divide-line">{waiting.map((r) => <li key={r.id} className="flex items-center gap-3 px-4 py-3"><span className="min-w-0 flex-1"><span className="block text-sm font-medium">{r.title}</span><span className="block text-sm text-muted">{r.question}</span></span><Button small variant="outline" onClick={() => setOpen(r)}>Answer</Button></li>)}</ul>
            )}
          </section>
          <section>
            <h2 className="text-lg">New message from the client</h2>
            <p className="mb-3 text-sm text-muted">Paste a later email or chat. Requests outside the approved scope are flagged.</p>
            <form onSubmit={send} className="card space-y-3 p-4">
              {failed && <Notice tone="error">{failed}</Notice>}
              <Field label="Client message">{(fid) => <textarea id={fid} rows={5} required minLength={5} maxLength={12000} value={text} onChange={(e) => setText(e.target.value)} className="field" />}</Field>
              <Button type="submit" busy={busy === "message"} disabled={text.trim().length < 5}>Check message</Button>
              {result && <div role="status" className="rounded-lg bg-paper px-3 py-2.5 text-sm">
                {result.scope_changes.length > 0 && <p className="font-medium text-conflict">{plural(result.scope_changes.length, "request")} outside the approved scope: {result.scope_changes.join(", ")}</p>}
                <p>{plural(result.added.length, "new requirement")}, {plural(result.updated.length, "open item")} updated. <Link href={`/projects/${id}/requirements`} className="font-medium underline underline-offset-4">Review requirements</Link></p>
              </div>}
            </form>
          </section>
        </div>
      </div>
      <AnswerDialog projectId={id} requirement={open && open !== "general" ? open : undefined} open={!!open} onClose={() => setOpen(null)} />
    </>
  );
}
