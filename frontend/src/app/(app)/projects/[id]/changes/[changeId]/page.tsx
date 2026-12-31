"use client";
import { ArrowDown, ArrowRight, ChevronLeft } from "lucide-react";
import dynamic from "next/dynamic";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useMemo, useState } from "react";
import { ChannelSelect, RealClientCheck } from "@/components/answer-dialog";
import { Badge, Button, Dialog, EngineTag, Field, LinkButton, Loaded, Notice, SEVERITY_LABEL, Skeleton, useAction } from "@/components/ui";
import { api, refreshProject, useApi } from "@/lib/api";
import { plural, when } from "@/lib/format";
import type { Change, Channel, Reach } from "@/lib/types";

const ProjectMap = dynamic(() => import("@/components/project-map").then((m) => m.ProjectMap), { ssr: false, loading: () => <Skeleton rows={4} /> });
const GROUPS: [Reach, string, string, string][] = [
  ["changed", "Changing", "The decision itself", "bg-conflict"], ["direct", "Directly affected", "One step away in the map", "bg-unclear"],
  ["indirect", "Indirectly affected", "Reached through another component", "bg-mark"], ["new", "Newly required", "Not in the project yet", "bg-pending"],
];

function ConfirmForm({ projectId, change, done }: { projectId: string; change: Change; done: (c: Change) => void }) {
  const [statement, setStatement] = useState("");
  const [channel, setChannel] = useState<Channel>("call");
  const [real, setReal] = useState(false);
  const { busy, error, run } = useAction();
  return (
    <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); run("save", async () => { const c = await api<Change>("POST", `/projects/${projectId}/changes/${change.id}/client-confirmation`, { statement, channel, from_real_client: true }); await refreshProject(projectId); done(c); }, "Client decision recorded"); }}>
      <p className="text-sm text-muted">Your what-if: “{change.new_text}” If the client put it differently, the impact is analysed again.</p>
      {error && <Notice tone="error">{error}</Notice>}
      <Field label="Client’s decision, in their words">{(id) => <textarea id={id} rows={3} required maxLength={4000} value={statement} onChange={(e) => setStatement(e.target.value)} className="field" />}</Field>
      <Field label="How they told you">{(id) => <ChannelSelect id={id} value={channel} onChange={setChannel} />}</Field>
      <RealClientCheck checked={real} onChange={setReal} />
      <Button type="submit" busy={busy === "save"} disabled={!real || !statement.trim()}>Save decision</Button>
    </form>
  );
}

function Review({ projectId, c, reload }: { projectId: string; c: Change; reload: () => void }) {
  const draft = c.status === "draft";
  const [skipped, setSkipped] = useState<Set<string>>(new Set());
  const [confirming, setConfirming] = useState(false);
  const { busy, error, run } = useAction();
  const url = `/projects/${projectId}/changes/${c.id}`;
  const act = (key: string, path: string, body: unknown, done: string) => run(key, async () => { await api("POST", url + path, body); await refreshProject(projectId); }, done);
  const nodes = useMemo(() => c.preview_nodes.map((n) => ({ ...n, id: n.key })), [c.preview_nodes]);
  const edges = useMemo(() => c.preview_edges.map((e) => ({ id: `${e.source}>${e.target}`, source: e.source, target: e.target, kind: e.kind, isNew: e.new })), [c.preview_edges]);
  const accepted = c.impacts.filter((i) => !skipped.has(i.id));
  const obsolete = c.impacts.filter((i) => i.obsolete).length;
  const toggle = (id: string) => setSkipped((s) => { const n = new Set(s); if (!n.delete(id)) n.add(id); return n; });
  return (
    <>
      <Link href={`/projects/${projectId}/changes`} className="mb-3 inline-flex items-center gap-1 text-sm text-muted hover:text-ink"><ChevronLeft size={15} />All changes</Link>
      <h1 className="text-[1.65rem] leading-tight">Impact of changing {c.requirement_ref}</h1>
      <div className="mt-5 grid items-stretch gap-3 md:grid-cols-[1fr_auto_1fr]">
        <div className="card p-5"><p className="text-sm text-muted">{draft ? "Current decision" : "Before"}</p><p className="mt-1 font-medium">{c.old_title}</p><p className="mt-1 text-muted">{c.old_text}</p></div>
        <div className="grid place-items-center text-faint"><ArrowRight className="hidden md:block" aria-hidden /><ArrowDown className="md:hidden" aria-hidden /></div>
        <div className="rounded-xl border-2 border-ink bg-card p-5"><p className="text-sm text-muted">{c.is_what_if ? "What if" : "New client decision"}</p><p className="mt-1 font-medium">{c.new_title}</p><p className="mt-1"><span className={c.is_what_if ? "" : "quote"}>{c.new_text}</span></p></div>
      </div>
      <div className="mt-4 space-y-3">
        {error && <Notice tone="error">{error}</Notice>}
        {c.is_stale && <Notice tone="warn" action={<Button small busy={busy === "again"} onClick={() => act("again", "/reanalyse", {}, "Analysis updated")}>Analyse again</Button>}>The project changed after this analysis. Analyse it again before deciding.</Notice>}
        {draft && c.is_what_if && <Notice action={<Button small onClick={() => setConfirming(true)}>Record client decision</Button>}>This is a what-if. It can be applied once the real client confirms it.</Notice>}
        {c.status === "applied" && <Notice action={<LinkButton small variant="outline" href={`/projects/${projectId}/map`}>Open the updated map</LinkButton>}>Applied {c.decided_at && when(c.decided_at)}. Earlier versions are kept in the history.</Notice>}
        {c.status === "rejected" && <Notice>Rejected {c.decided_at && when(c.decided_at)}. Nothing in the project was changed.</Notice>}
      </div>

      <section className="mt-6 max-w-3xl"><div className="mb-1.5 flex flex-wrap items-center gap-2"><h2 className="text-lg">What this means</h2><EngineTag engine={c.engine} /></div><p>{c.explanation}</p>{c.notice && <p className="mt-1 text-sm text-unclear">{c.notice}</p>}</section>

      {draft && nodes.length > 0 && <section className="mt-8"><h2 className="text-lg">Proposed map</h2><p className="mb-3 text-sm text-muted">A preview with every change accepted. Unmarked components are not affected.</p><ProjectMap nodes={nodes} edges={edges} height="h-[min(36rem,65dvh)]" /></section>}

      <section className="mt-8">
        <div className="mb-3"><h2 className="text-lg">Affected components</h2><p className="text-sm text-muted">{draft ? "Untick anything you do not want touched." : "What was accepted when this was decided."} Obsolete components are marked, never deleted.</p></div>
        <div className="space-y-6">{GROUPS.map(([reach, title, hint, dot]) => { const rows = c.impacts.filter((i) => i.reach === reach); return rows.length > 0 && (
          <div key={reach}><h3 className="mb-2 flex items-center gap-2 text-base"><i className={`size-2.5 rounded-full ${dot}`} aria-hidden />{title} <span className="font-normal text-muted">{rows.length}. {hint}.</span></h3>
            <ul className="card divide-y divide-line">{rows.map((i) => { const on = draft ? !skipped.has(i.id) : i.accepted; return (
              <li key={i.id}><label className={`flex gap-3.5 px-5 py-3.5 ${draft ? "cursor-pointer hover:bg-paper" : ""} ${on ? "" : "opacity-55"}`}>
                <input type="checkbox" className="mt-1 size-4 shrink-0" checked={on} disabled={!draft} onChange={() => toggle(i.id)} aria-label={`Accept the effect on ${i.label}`} />
                <span className="min-w-0"><span className="flex flex-wrap items-center gap-2"><span className="font-medium">{i.label}</span><span className="text-sm text-muted">{i.group}</span>{i.obsolete && <Badge tone="high">May be obsolete</Badge>}{!draft && !i.accepted && <Badge tone="neutral">Left as it was</Badge>}</span>
                  <span className="block text-sm text-muted">{i.reason}</span>
                  {i.path.length > 1 && <span className="mt-1 flex flex-wrap items-center gap-1 text-xs">{i.path.map((p, n) => <span key={n} className="inline-flex items-center gap-1">{n > 0 && <ArrowRight size={11} className="text-faint" aria-label="depends on" />}<span className="rounded bg-ink/[0.06] px-1.5 py-0.5">{p}</span></span>)}</span>}
                </span></label></li>); })}</ul></div>); })}</div>
      </section>

      <div className="mt-8 grid gap-8 lg:grid-cols-2">
        <section><h2 className="mb-2 text-lg">Risks that change</h2>
          {!c.risk_changes.new?.length && !c.risk_changes.easing?.length ? <p className="text-muted">No risk is added or removed.</p> : <ul className="card divide-y divide-line">
            {c.risk_changes.new?.map((r) => <li key={r.title} className="px-5 py-3.5"><p className="flex flex-wrap items-center gap-2 font-medium">{r.title}<Badge tone={r.severity}>{SEVERITY_LABEL[r.severity]}</Badge></p><p className="text-sm text-muted">{r.why} {r.consequence}</p><p className="mt-1 text-sm"><span className="font-medium">Ask:</span> {r.question}</p></li>)}
            {c.risk_changes.easing?.map((t) => <li key={t} className="px-5 py-3.5 text-sm text-muted">No longer applies: {t}</li>)}
          </ul>}</section>
        {c.ai_suggestions.length > 0 && <section><h2 className="mb-2 text-lg">Links the AI suggests checking</h2><ul className="space-y-2 rounded-xl border border-dashed border-faint p-4 text-sm">{c.ai_suggestions.map((s) => <li key={s.source + s.target}><span className="font-medium">{s.source} depends on {s.target}?</span> <span className="text-muted">{s.why}</span></li>)}<li className="text-muted">Not part of this change. Add them on the project map if you agree.</li></ul></section>}
      </div>

      {draft && <div className="sticky bottom-0 z-10 -mx-4 mt-10 flex flex-wrap items-center gap-3 border-t border-line bg-card/95 px-4 py-4 backdrop-blur sm:-mx-8 sm:px-8">
        <p className="mr-auto text-sm">{accepted.length} of {plural(c.impacts.length, "effect")} accepted, {obsolete} may become obsolete</p>
        <Button variant="danger" busy={busy === "reject"} onClick={() => act("reject", "/reject", {}, "Change rejected. The project is unchanged.")}>Reject change</Button>
        <Button busy={busy === "apply"} disabled={c.is_what_if || c.is_stale} onClick={() => act("apply", "/apply", { accepted: accepted.map((i) => i.id) }, "Change applied and a new version saved")}>Approve and apply</Button>
      </div>}
      <Dialog title="Record the client’s decision" open={confirming} onClose={() => setConfirming(false)}><ConfirmForm projectId={projectId} change={c} done={() => { setConfirming(false); setSkipped(new Set()); reload(); }} /></Dialog>
    </>
  );
}

export default function ChangePage() {
  const { id, changeId } = useParams<{ id: string; changeId: string }>();
  const { data, error, mutate } = useApi<Change>(`/projects/${id}/changes/${changeId}`);
  return <Loaded data={data} error={error} retry={() => mutate()} rows={5}>{(c) => <Review projectId={id} c={c} reload={() => mutate()} />}</Loaded>;
}
