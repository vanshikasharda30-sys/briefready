"use client";
import { RefreshCw } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { useProjectId } from "@/components/shell";
import { Badge, Button, Dialog, Empty, Field, Loaded, Notice, PageHeader, Quote, SEVERITY_LABEL, useAction } from "@/components/ui";
import { api, refreshProject, useApi } from "@/lib/api";
import { engineName, plural } from "@/lib/format";
import type { Risk, RiskStatus } from "@/lib/types";

const KINDS: Record<string, string> = {
  vague_requirement: "Vague requirement", missing_decision: "Missing decision", unclear_deadline: "Unclear deadline", unrealistic_timeline: "Unrealistic timeline",
  contradiction: "Contradiction", undefined_deliverable: "Undefined deliverable", missing_dependency: "Missing dependency", scope_creep: "Scope change",
  change: "From an approved change", suspicious_input: "Safety check", ai_observation: "AI observation",
};
const STATUS: Record<RiskStatus, string> = { open: "Open", tracking: "Tracking", resolved: "Resolved", dismissed: "Dismissed" };

function RiskCard({ r, projectId, onDecide }: { r: Risk; projectId: string; onDecide: (r: Risk, s: "resolved" | "dismissed") => void }) {
  const { busy, run } = useAction();
  const set = (status: RiskStatus, done: string) => run(status, async () => { await api("PATCH", `/projects/${projectId}/risks/${r.id}`, { status, note: "" }); await refreshProject(projectId); }, done);
  const settled = r.status === "resolved" || r.status === "dismissed";
  return (
    <li className={`card p-5 ${settled ? "opacity-75" : ""}`}>
      <div className="flex flex-wrap items-center gap-1.5"><Badge tone={r.severity}>{SEVERITY_LABEL[r.severity]}</Badge><Badge tone="neutral">{KINDS[r.kind] ?? r.kind}</Badge><Badge tone={r.status === "resolved" ? "confirmed" : r.status === "tracking" ? "pending" : "neutral"}>{STATUS[r.status]}</Badge>{r.engine !== "rules" && <Badge tone="pending">{engineName(r.engine)}</Badge>}</div>
      <h3 className="mt-2 text-lg">{r.title}</h3>
      <p className="mt-1 flex flex-wrap items-baseline gap-x-2">{r.source_text && (r.source_label.startsWith("Client") ? <Quote>{r.source_text}</Quote> : <span className="text-sm">{r.source_text}</span>)}<span className="text-xs text-muted">{r.source_label}</span></p>
      <dl className="mt-3 grid gap-x-6 gap-y-3 text-sm sm:grid-cols-3">
        <div><dt className="font-medium">Why it matters</dt><dd className="text-muted">{r.why}</dd></div><div><dt className="font-medium">What could happen</dt><dd className="text-muted">{r.consequence}</dd></div><div><dt className="font-medium">Ask the client</dt><dd className="text-muted">{r.question}</dd></div>
      </dl>
      {r.cleared && !settled && <p className="mt-3 rounded-lg bg-confirmed-soft px-3 py-2 text-sm text-confirmed">The cause of this risk is gone. Resolve it if you agree.</p>}
      {r.resolution_note && <p className="mt-3 text-sm"><span className="font-medium">Note:</span> {r.resolution_note}</p>}
      <div className="mt-4 flex flex-wrap items-center gap-2">
        {settled ? <Button small variant="outline" busy={busy === "open"} onClick={() => set("open", "Risk reopened")}>Reopen</Button> : <>
          <Button small variant={r.cleared ? "primary" : "outline"} onClick={() => onDecide(r, "resolved")}>Resolve</Button>
          {r.status === "open" ? <Button small variant="outline" busy={busy === "tracking"} onClick={() => set("tracking", "Now tracking this risk")}>Track</Button> : <Button small variant="outline" busy={busy === "open"} onClick={() => set("open", "Stopped tracking")}>Stop tracking</Button>}
          <Button small variant="ghost" onClick={() => onDecide(r, "dismissed")}>Dismiss</Button></>}
        {r.requirement_id && <Link href={`/projects/${projectId}/requirements#${r.requirement_id}`} className="ml-auto text-sm underline underline-offset-4">Open the requirement</Link>}
      </div>
    </li>
  );
}

function DecideForm({ projectId, risk, status, done }: { projectId: string; risk: Risk; status: "resolved" | "dismissed"; done: () => void }) {
  const [note, setNote] = useState("");
  const { busy, error, run } = useAction();
  return (
    <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); run("save", async () => { await api("PATCH", `/projects/${projectId}/risks/${risk.id}`, { status, note }); await refreshProject(projectId); done(); }, status === "resolved" ? "Risk resolved" : "Risk dismissed"); }}>
      <p>{risk.title}</p>{error && <Notice tone="error">{error}</Notice>}
      <Field label={status === "resolved" ? "How was it resolved? (optional)" : "Why does it not apply? (optional)"}>{(id) => <textarea id={id} rows={3} maxLength={1000} value={note} onChange={(e) => setNote(e.target.value)} className="field" />}</Field>
      <Button type="submit" busy={busy === "save"}>{status === "resolved" ? "Resolve risk" : "Dismiss risk"}</Button>
    </form>
  );
}

export default function RisksPage() {
  const id = useProjectId();
  const { data, error, mutate } = useApi<Risk[]>(`/projects/${id}/risks`);
  const [view, setView] = useState<"active" | "cleared" | "settled">("active");
  const [deciding, setDeciding] = useState<{ risk: Risk; status: "resolved" | "dismissed" } | null>(null);
  const [result, setResult] = useState<{ added: number; engine: string; notice: string } | null>(null);
  const { busy, run } = useAction();
  const isSettled = (r: Risk) => r.status === "resolved" || r.status === "dismissed";
  const views = {
    active: (data ?? []).filter((r) => !isSettled(r) && !r.cleared), cleared: (data ?? []).filter((r) => !isSettled(r) && r.cleared), settled: (data ?? []).filter(isSettled),
  };
  const names = { active: "Unresolved", cleared: "Ready to resolve", settled: "Resolved or dismissed" };
  return (
    <>
      <PageHeader title="Risks" actions={<Button variant="outline" busy={busy === "scan"} onClick={() => run("scan", async () => { setResult(await api("POST", `/projects/${id}/risks/rescan`)); await refreshProject(id); })}><RefreshCw size={15} />Check again</Button>}>Vague wording, missing decisions, tight timelines and scope that grew after approval.</PageHeader>
      {result && <div className="mb-4"><Notice tone={result.notice ? "warn" : "info"}>{result.added ? `${plural(result.added, "new risk")} found` : "No new risks found"} by the {result.engine === "rules" ? "built-in rule engine" : "rules and live AI"}. {result.notice}</Notice></div>}
      <div role="group" aria-label="Filter risks" className="mb-4 flex flex-wrap gap-1.5">{(Object.keys(views) as (keyof typeof views)[]).map((v) => <button key={v} aria-pressed={view === v} onClick={() => setView(v)} className={`min-h-8 rounded-lg px-3 text-sm font-medium ${view === v ? "bg-ink text-white" : "border border-line bg-card text-muted hover:text-ink"}`}>{names[v]} <span className="tabular-nums opacity-60">{views[v].length}</span></button>)}</div>
      <Loaded data={data} error={error} retry={() => mutate()} rows={4}>{() => views[view].length === 0 ? <Empty title={view === "active" ? "No unresolved risks" : "Nothing here"}>{view === "active" ? "Check again after the client sends something new." : view === "cleared" ? "When an answer removes the cause of a risk, it moves here for you to close." : "Risks you resolve or dismiss are kept here."}</Empty> : (
        <ul className="space-y-3">{views[view].map((r) => <RiskCard key={r.id} r={r} projectId={id} onDecide={(risk, status) => setDeciding({ risk, status })} />)}</ul>
      )}</Loaded>
      <Dialog title={deciding?.status === "dismissed" ? "Dismiss risk" : "Resolve risk"} open={!!deciding} onClose={() => setDeciding(null)}>{deciding && <DecideForm projectId={id} {...deciding} done={() => setDeciding(null)} />}</Dialog>
    </>
  );
}
