"use client";
import { useState } from "react";
import { api, refreshProject } from "@/lib/api";
import { plural } from "@/lib/format";
import type { Absorbed, Channel, Requirement } from "@/lib/types";
import { Button, Dialog, Field, Notice, useAction, useToast } from "./ui";

export const CHANNELS: Record<Channel, string> = { call: "Phone or video call", email: "Email", chat: "Chat message", meeting: "Meeting", other: "Other" };

export function ChannelSelect({ id, value, onChange }: { id: string; value: Channel; onChange: (c: Channel) => void }) {
  return <select id={id} value={value} onChange={(e) => onChange(e.target.value as Channel)} className="field">{Object.entries(CHANNELS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select>;
}

export function RealClientCheck({ checked, onChange }: { checked: boolean; onChange: (v: boolean) => void }) {
  return <label className="flex items-start gap-3 text-sm"><input type="checkbox" checked={checked} onChange={(e) => onChange(e.target.checked)} className="mt-0.5 size-4" /><span>My real client said this. It is not a simulator reply or my own assumption.</span></label>;
}

function AnswerForm({ projectId, requirement, onDone }: { projectId: string; requirement?: Requirement; onDone: () => void }) {
  const [question, setQuestion] = useState(requirement?.question ?? "");
  const [answer, setAnswer] = useState("");
  const [channel, setChannel] = useState<Channel>("call");
  const [real, setReal] = useState(false);
  const { busy, error, run } = useAction();
  const toast = useToast();
  const submit = (e: React.FormEvent) => {
    e.preventDefault();
    run("save", async () => {
      const { result } = await api<{ result: Absorbed }>("POST", `/projects/${projectId}/responses`, { answer, question, channel, requirement_id: requirement?.id ?? null, from_real_client: true });
      await refreshProject(projectId);
      const parts = [result.added.length && `${plural(result.added.length, "new requirement")} found`, result.scope_changes.length && `${result.scope_changes.length} outside the approved scope`].filter(Boolean);
      toast(`Answer recorded${parts.length ? `: ${parts.join(", ")}` : "."}`);
      onDone();
    });
  };
  return (
    <form onSubmit={submit} className="space-y-4">
      {requirement && <p className="text-sm text-muted">For {requirement.ref}, {requirement.title}. A clear decision moves it to confirmed. You still approve it yourself.</p>}
      {error && <Notice tone="error">{error}</Notice>}
      <Field label="Question you asked">{(id) => <textarea id={id} rows={2} maxLength={1000} value={question} onChange={(e) => setQuestion(e.target.value)} className="field" />}</Field>
      <Field label="Client’s answer, in their words">{(id) => <textarea id={id} rows={4} required maxLength={4000} value={answer} onChange={(e) => setAnswer(e.target.value)} className="field" />}</Field>
      <Field label="How they told you">{(id) => <ChannelSelect id={id} value={channel} onChange={setChannel} />}</Field>
      <RealClientCheck checked={real} onChange={setReal} />
      <Button type="submit" busy={busy === "save"} disabled={!real || !answer.trim()}>Save answer</Button>
    </form>
  );
}

export function AnswerDialog({ projectId, requirement, open, onClose }: { projectId: string; requirement?: Requirement; open: boolean; onClose: () => void }) {
  return <Dialog title="Record a client answer" open={open} onClose={onClose}><AnswerForm projectId={projectId} requirement={requirement} onDone={onClose} /></Dialog>;
}
