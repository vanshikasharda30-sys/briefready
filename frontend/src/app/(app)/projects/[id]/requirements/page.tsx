"use client";
import { Check, Pencil, Plus, RotateCcw, X } from "lucide-react";
import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { AnswerDialog } from "@/components/answer-dialog";
import { EvidenceText } from "@/components/evidence-text";
import { useProjectId } from "@/components/shell";
import { APPROVAL_LABEL, Badge, Button, CATEGORY_LABEL, Dialog, Empty, EngineTag, Field, LinkButton, Loaded, Notice, PageHeader, Quote, Sample, useAction } from "@/components/ui";
import { api, refreshProject, useApi } from "@/lib/api";
import type { Category, ClientMessage, Project, Requirement } from "@/lib/types";

type Filter = "all" | Category | "approved" | "scope";

function EditForm({ projectId, requirement: r, done }: { projectId: string; requirement?: Requirement; done: () => void }) {
  const [f, setF] = useState({ title: r?.title ?? "", description: r?.description ?? "", category: r?.category ?? "missing", confidence: r?.confidence ?? "medium", risk: r?.risk ?? "", question: r?.question ?? "", quote: "" });
  const { busy, error, run } = useAction();
  const set = (k: keyof typeof f) => (e: { target: { value: string } }) => setF((v) => ({ ...v, [k]: e.target.value }));
  const submit = (e: React.FormEvent) => {
    e.preventDefault();
    const { quote, category, confidence, ...common } = f;
    run("save", async () => {
      if (r) await api("PATCH", `/projects/${projectId}/requirements/${r.id}`, { ...common, confidence, ...(category === r.category ? {} : { category }) });
      else await api("POST", `/projects/${projectId}/requirements`, { ...common, quote });
      await refreshProject(projectId); done();
    }, r ? "Requirement updated" : "Requirement added");
  };
  return (
    <form onSubmit={submit} className="space-y-4">
      {error && <Notice tone="error">{error}</Notice>}
      <Field label="Title">{(id) => <input id={id} required maxLength={200} value={f.title} onChange={set("title")} className="field" />}</Field>
      <Field label="Description">{(id) => <textarea id={id} rows={3} maxLength={2000} value={f.description} onChange={set("description")} className="field" />}</Field>
      {r ? (
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Category">{(id) => <select id={id} value={f.category} onChange={set("category")} className="field">{Object.entries(CATEGORY_LABEL).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</select>}</Field>
          <Field label="Confidence">{(id) => <select id={id} value={f.confidence} onChange={set("confidence")} className="field"><option value="high">High</option><option value="medium">Medium</option><option value="low">Low</option></select>}</Field>
        </div>
      ) : (
        <Field label="Client’s words (optional)" hint="Copy the supporting words from the client message. Without them, this is added as missing information.">{(id) => <textarea id={id} rows={2} value={f.quote} onChange={set("quote")} className="field" />}</Field>
      )}
      <Field label="Potential risk">{(id) => <textarea id={id} rows={2} maxLength={1000} value={f.risk} onChange={set("risk")} className="field" />}</Field>
      <Field label="Clarification question">{(id) => <textarea id={id} rows={2} maxLength={1000} value={f.question} onChange={set("question")} className="field" />}</Field>
      <Button type="submit" busy={busy === "save"}>{r ? "Save changes" : "Add requirement"}</Button>
    </form>
  );
}

function RequirementCard({ r, projectId, active, onFocus, onAnswer, onEdit }: { r: Requirement; projectId: string; active: boolean; onFocus: () => void; onAnswer: () => void; onEdit: () => void }) {
  const { busy, run } = useAction();
  const decide = (status: "approved" | "rejected" | "pending", done: string) => run(status, async () => { await api("POST", `/projects/${projectId}/requirements/${r.id}/approval`, { status }); await refreshProject(projectId); }, done);
  const approved = r.approval_status === "approved", rejected = r.approval_status === "rejected";
  return (
    <li id={r.id} onMouseEnter={onFocus} className={`card scroll-mt-20 p-5 transition-shadow ${active ? "border-ink/40 shadow-lift" : ""} ${rejected ? "opacity-70" : ""}`}>
      <div className="flex flex-wrap items-center gap-1.5">
        <span className="mr-1 text-sm tabular-nums text-muted">{r.ref}</span>
        <Badge tone={r.category}>{CATEGORY_LABEL[r.category]}</Badge>
        {r.approval_status !== "pending" || r.category === "confirmed" ? <Badge tone={r.approval_status}>{APPROVAL_LABEL[r.approval_status]}</Badge> : <Badge tone="neutral">{APPROVAL_LABEL.pending}</Badge>}
        <Badge tone="neutral">{r.confidence[0].toUpperCase() + r.confidence.slice(1)} confidence</Badge>
        {r.is_scope_change && <Badge tone="scope">New scope</Badge>}
      </div>
      <h3 className="mt-2 text-lg">{r.title}</h3>
      {r.description && !r.sources.some((s) => r.description.includes(s.quote)) && <p className="text-muted">{r.description}</p>}
      <div className="mt-3 space-y-2">
        {r.sources.length === 0 ? <p className="text-sm text-muted">No client words on this.</p> : r.sources.map((s) => (
          <div key={s.id} className="flex flex-wrap items-baseline gap-x-2"><Quote muted={s.superseded}>{s.quote}</Quote><span className="text-xs text-muted">{s.kind === "message" ? "Client message" : "Client answer"}{s.superseded && ", replaced later"}</span>{s.is_sample && <Sample />}</div>
        ))}
      </div>
      <dl className="mt-4 grid gap-x-6 gap-y-3 text-sm sm:grid-cols-2">
        <div><dt className="font-medium">Potential risk</dt><dd className="text-muted">{r.risk || "None noted"}</dd></div>
        <div><dt className="font-medium">Ask the client</dt><dd className="text-muted">{r.question || "Nothing to ask"}</dd></div>
      </dl>
      {r.note && <p className="mt-3 rounded-lg bg-unclear-soft px-3 py-2 text-sm text-unclear">{r.note}</p>}
      {!r.approvable && !rejected && !approved && <p className="mt-3 text-sm text-muted">Cannot be approved yet. {r.blocked_reason}</p>}
      <div className="mt-4 flex flex-wrap gap-2">
        {!approved && !rejected && r.approvable && <Button small busy={busy === "approved"} onClick={() => decide("approved", `${r.ref} approved`)}><Check size={14} />Approve</Button>}
        {!approved && !rejected && <Button small variant={r.approvable ? "outline" : "primary"} onClick={onAnswer}>Record client answer</Button>}
        {!approved && !rejected && <Button small variant="outline" onClick={onEdit}><Pencil size={13} />Edit</Button>}
        {!approved && !rejected && <Button small variant="danger" busy={busy === "rejected"} onClick={() => decide("rejected", `${r.ref} rejected`)}><X size={14} />Reject</Button>}
        {approved && <LinkButton small variant="outline" href={`/projects/${projectId}/changes?requirement=${r.id}`}>Change this</LinkButton>}
        {(approved || rejected) && <Button small variant="ghost" busy={busy === "pending"} onClick={() => decide("pending", `${r.ref} reopened`)}><RotateCcw size={13} />{approved ? "Withdraw approval" : "Reopen"}</Button>}
      </div>
    </li>
  );
}

export default function RequirementsPage() {
  const id = useProjectId();
  const { data: project } = useApi<Project>(`/projects/${id}`);
  const { data: messages } = useApi<ClientMessage[]>(`/projects/${id}/messages`);
  const { data, error, mutate } = useApi<Requirement[]>(`/projects/${id}/requirements`);
  const [filter, setFilter] = useState<Filter>("all");
  const [active, setActive] = useState<string | null>(null);
  const [answering, setAnswering] = useState<Requirement | null>(null);
  const [editing, setEditing] = useState<Requirement | "new" | null>(null);

  const tabs = useMemo(() => {
    const rows = data ?? [];
    const by = (c: Category) => rows.filter((r) => r.category === c);
    return ([["all", "All", rows], ["confirmed", "Confirmed", by("confirmed")], ["unclear", "Unclear", by("unclear")], ["missing", "Missing", by("missing")], ["contradiction", "Contradictions", by("contradiction")], ["approved", "Approved", rows.filter((r) => r.approval_status === "approved")], ["scope", "New scope", rows.filter((r) => r.is_scope_change)]] as [Filter, string, Requirement[]][])
      .filter(([key, , list]) => key === "all" || list.length > 0);
  }, [data]);
  const shown = tabs.find(([k]) => k === filter)?.[2] ?? data ?? [];
  const loaded = !!data;
  useEffect(() => {
    // Links from other pages point at one requirement, which only exists once the list has loaded.
    if (loaded && window.location.hash) document.getElementById(window.location.hash.slice(1))?.scrollIntoView({ block: "center" });
  }, [loaded]);
  const pick = (rid: string) => { setFilter("all"); setActive(rid); requestAnimationFrame(() => document.getElementById(rid)?.scrollIntoView({ block: "center", behavior: "smooth" })); };

  return (
    <>
      <PageHeader title="Requirements" actions={<Button variant="outline" onClick={() => setEditing("new")}><Plus size={16} />Add requirement</Button>}>Only items backed by the client’s own words can be approved.</PageHeader>
      <div className="grid items-start gap-6 lg:grid-cols-[20rem_minmax(0,1fr)]">
        <aside className="card p-5 lg:sticky lg:top-6 lg:max-h-[calc(100dvh-3rem)] lg:overflow-y-auto">
          <h2 className="mb-2 text-base">Client’s words</h2>
          {messages?.map((m) => (
            <div key={m.id} className="mt-3 first:mt-0">
              {m.kind === "follow_up" && <p className="mb-1 text-xs font-medium text-muted">Follow-up message</p>}
              <EvidenceText body={m.body} documentId={m.id} requirements={data ?? []} active={active} onPick={pick} />
              {m.injection_flags.length > 0 && <div className="mt-2"><Notice tone="warn">This text {m.injection_flags.join(" and ")}. It was treated as data only.</Notice></div>}
            </div>
          ))}
          {project && <div className="mt-4 space-y-2 border-t border-line pt-3"><EngineTag engine={project.analysis_engine} />{project.analysis_notice && <p className="text-sm text-unclear">{project.analysis_notice}</p>}<p className="text-sm text-muted">Highlighted passages are used as evidence. <Link className="text-ink underline underline-offset-4" href={`/projects/${id}/answers`}>Add a new client message</Link></p></div>}
        </aside>
        <div>
          <div role="group" aria-label="Filter requirements" className="mb-4 flex flex-wrap gap-1.5">
            {tabs.map(([key, label, list]) => <button key={key} aria-pressed={filter === key} onClick={() => setFilter(key)} className={`min-h-8 rounded-lg px-3 text-sm font-medium ${filter === key ? "bg-ink text-white" : "border border-line bg-card text-muted hover:text-ink"}`}>{label} <span className="tabular-nums opacity-60">{list.length}</span></button>)}
          </div>
          <Loaded data={data} error={error} retry={() => mutate()} rows={5}>{() => shown.length === 0 ? <Empty title="Nothing here">No requirement matches this filter.</Empty> : (
            <ul className="space-y-3">{shown.map((r) => <RequirementCard key={r.id} r={r} projectId={id} active={active === r.id} onFocus={() => setActive(r.id)} onAnswer={() => setAnswering(r)} onEdit={() => setEditing(r)} />)}</ul>
          )}</Loaded>
        </div>
      </div>
      <AnswerDialog projectId={id} requirement={answering ?? undefined} open={!!answering} onClose={() => setAnswering(null)} />
      <Dialog title={editing === "new" ? "Add a requirement" : "Edit requirement"} open={!!editing} onClose={() => setEditing(null)}>
        <EditForm projectId={id} requirement={editing === "new" || !editing ? undefined : editing} done={() => setEditing(null)} />
      </Dialog>
    </>
  );
}
