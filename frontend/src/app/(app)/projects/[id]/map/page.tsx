"use client";
import { Plus, Trash2 } from "lucide-react";
import dynamic from "next/dynamic";
import Link from "next/link";
import { useMemo, useState } from "react";
import { useProjectId } from "@/components/shell";
import { APPROVAL_LABEL, Badge, Button, Dialog, Empty, Field, Loaded, NODE_LABEL, Notice, PageHeader, Quote, Sample, Skeleton, useAction } from "@/components/ui";
import { api, refreshProject, useApi } from "@/lib/api";
import type { Graph, GraphNode, NodeStatus, Requirement } from "@/lib/types";

const ProjectMap = dynamic(() => import("@/components/project-map").then((m) => m.ProjectMap), { ssr: false, loading: () => <Skeleton rows={4} /> });
const ORIGIN: Record<string, string> = { requirement: "From a requirement", ai_suggestion: "Suggested for this type of project", user: "Added by you", change: "Added by an approved change" };

function NodeForm({ projectId, node, groups, done }: { projectId: string; node?: GraphNode; groups: string[]; done: () => void }) {
  const [f, setF] = useState({ label: node?.label ?? "", group: node?.group ?? groups[0] ?? "Other", description: node?.description ?? "" });
  const { busy, error, run } = useAction();
  return (
    <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); run("save", async () => { await (node ? api("PATCH", `/projects/${projectId}/graph/nodes/${node.id}`, f) : api("POST", `/projects/${projectId}/graph/nodes`, f)); await refreshProject(projectId); done(); }, node ? "Component updated" : "Component added as a suggestion"); }}>
      {error && <Notice tone="error">{error}</Notice>}
      <Field label="Name">{(id) => <input id={id} required maxLength={120} value={f.label} onChange={(e) => setF({ ...f, label: e.target.value })} className="field" />}</Field>
      <Field label="Area" hint="Pick an area or type a new one.">{(id) => <><input id={id} required maxLength={60} list={`${id}-groups`} value={f.group} onChange={(e) => setF({ ...f, group: e.target.value })} className="field" /><datalist id={`${id}-groups`}>{groups.map((g) => <option key={g} value={g} />)}</datalist></>}</Field>
      <Field label="Description">{(id) => <textarea id={id} rows={3} maxLength={1000} value={f.description} onChange={(e) => setF({ ...f, description: e.target.value })} className="field" />}</Field>
      <Button type="submit" busy={busy === "save"}>{node ? "Save changes" : "Add component"}</Button>
    </form>
  );
}

function Details({ projectId, graph, node, reqs, onSelect, onEdit }: { projectId: string; graph: Graph; node: GraphNode; reqs: Requirement[]; onSelect: (id: string | null) => void; onEdit: () => void }) {
  const { busy, run } = useAction();
  const [target, setTarget] = useState("");
  const [kind, setKind] = useState("uses");
  const label = (id: string) => graph.nodes.find((n) => n.id === id)?.label ?? "";
  const about = reqs.filter((r) => r.id === node.requirement_id || (r.capability === node.key && r.approval_status !== "rejected"));
  const needs = graph.edges.filter((e) => e.source_id === node.id), neededBy = graph.edges.filter((e) => e.target_id === node.id);
  const url = `/projects/${projectId}/graph`;
  const act = (key: string, f: () => Promise<unknown>, done: string) => run(key, async () => { await f(); await refreshProject(projectId); }, done);
  return (
    <section aria-label={`${node.label} details`} className="card space-y-5 p-5 lg:max-h-[min(44rem,72dvh)] lg:overflow-y-auto">
      <div><div className="flex items-start justify-between gap-2"><Badge tone={node.status}>{NODE_LABEL[node.status]}</Badge><Button small variant="ghost" onClick={() => onSelect(null)}>Show whole map</Button></div><h2 className="mt-2 text-xl">{node.label}</h2><p className="text-sm text-muted">{node.group}. {node.description}</p><p className="mt-1 text-sm text-muted">{ORIGIN[node.origin]}</p></div>
      {node.needs_review && <div className="rounded-lg bg-mark-soft p-3 text-sm"><p className="font-medium">Affected by an approved change</p><p>{node.review_reason}</p><Button small className="mt-2" busy={busy === "review"} onClick={() => act("review", () => api("PATCH", `${url}/nodes/${node.id}`, { reviewed: true }), "Marked as reviewed")}>Mark as reviewed</Button></div>}
      {node.status === "obsolete" && node.review_reason && <p className="text-sm text-muted">{node.review_reason}</p>}
      <div><h3 className="mb-1.5 text-sm">Requirement and source</h3>
        {about.length === 0 ? <p className="text-sm text-muted">No requirement covers this yet. It is an idea to discuss, not agreed work.</p> : about.map((r) => (
          <div key={r.id} className="mb-3 text-sm"><Link className="font-medium underline underline-offset-4" href={`/projects/${projectId}/requirements#${r.id}`}>{r.ref} {r.title}</Link> <Badge tone={r.approval_status === "pending" ? "neutral" : r.approval_status}>{APPROVAL_LABEL[r.approval_status]}</Badge>
            {r.sources.filter((s) => !s.superseded).map((s) => <p key={s.id} className="mt-1"><Quote>{s.quote}</Quote> <span className="text-xs text-muted">{s.kind === "message" ? "Client message" : "Client answer"}</span> {s.is_sample && <Sample />}</p>)}
            {r.approval_status === "approved" && <Link className="mt-1 inline-block text-pending underline underline-offset-4" href={`/projects/${projectId}/changes?requirement=${r.id}`}>See what changing this affects</Link>}
          </div>))}
      </div>
      <div><h3 className="mb-1.5 text-sm">Depends on</h3>
        {needs.length === 0 && <p className="text-sm text-muted">Nothing</p>}
        <ul className="space-y-1.5">{needs.map((e) => <li key={e.id} className="flex items-start gap-2 text-sm"><span className="flex-1"><button className="font-medium underline-offset-4 hover:underline" onClick={() => onSelect(e.target_id)}>{label(e.target_id)}</button> <span className="text-muted">{e.kind === "requires" ? "(required)" : "(used)"}{e.why && `: ${e.why}`}</span></span><button aria-label={`Remove dependency on ${label(e.target_id)}`} disabled={!!busy} onClick={() => act(e.id, () => api("DELETE", `${url}/edges/${e.id}`), "Dependency removed")} className="rounded p-1 text-muted hover:bg-conflict-soft hover:text-conflict"><Trash2 size={14} /></button></li>)}</ul>
        <form className="mt-2 flex flex-wrap gap-1.5" onSubmit={(e) => { e.preventDefault(); act("link", async () => { await api("POST", `${url}/edges`, { source_id: node.id, target_id: target, kind }); setTarget(""); }, "Dependency added"); }}>
          <select aria-label="Component it depends on" required value={target} onChange={(e) => setTarget(e.target.value)} className="field min-h-8 flex-1 basis-32 !py-1 text-sm"><option value="">Add a dependency</option>{graph.nodes.filter((n) => n.id !== node.id && !needs.some((e) => e.target_id === n.id)).map((n) => <option key={n.id} value={n.id}>{n.label}</option>)}</select>
          <select aria-label="Kind of dependency" value={kind} onChange={(e) => setKind(e.target.value)} className="field min-h-8 !w-auto !py-1 text-sm"><option value="uses">Uses</option><option value="requires">Requires</option></select>
          <Button small type="submit" variant="outline" disabled={!target} busy={busy === "link"}>Add</Button>
        </form>
      </div>
      <div><h3 className="mb-1.5 text-sm">Needed by</h3>{neededBy.length === 0 ? <p className="text-sm text-muted">Nothing</p> : <p className="flex flex-wrap gap-x-3 gap-y-1 text-sm">{neededBy.map((e) => <button key={e.id} className="underline-offset-4 hover:underline" onClick={() => onSelect(e.source_id)}>{label(e.source_id)}</button>)}</p>}</div>
      <div className="flex flex-wrap gap-2 border-t border-line pt-4"><Button small variant="outline" onClick={onEdit}>Edit component</Button>{node.origin === "user" && <Button small variant="danger" busy={busy === "delete"} onClick={() => act("delete", async () => { await api("DELETE", `${url}/nodes/${node.id}`); onSelect(null); }, "Component removed")}>Remove</Button>}</div>
    </section>
  );
}

export default function MapPage() {
  const id = useProjectId();
  const { data, error, mutate } = useApi<Graph>(`/projects/${id}/graph`);
  const { data: reqs = [] } = useApi<Requirement[]>(`/projects/${id}/requirements`);
  const [selected, setSelected] = useState<string | null>(null);
  const [form, setForm] = useState<"new" | "edit" | null>(null);
  const { busy, run } = useAction();
  const nodes = useMemo(() => (data?.nodes ?? []).map((n) => ({ ...n, review: n.needs_review })), [data]);
  const edges = useMemo(() => (data?.edges ?? []).map((e) => ({ id: e.id, source: e.source_id, target: e.target_id, kind: e.kind })), [data]);
  const node = data?.nodes.find((n) => n.id === selected);
  const groups = [...new Set(data?.nodes.map((n) => n.group))];
  const move = (positions: { id: string; x: number; y: number }[]) => run("move", async () => {
    const at = new Map(positions.map((p) => [p.id, p]));
    await mutate((g) => g && { ...g, nodes: g.nodes.map((n) => ({ ...n, ...at.get(n.id) })) }, { revalidate: false });
    await api("PUT", `/projects/${id}/graph/positions`, { positions });
  });
  const connect = (source_id: string, target_id: string) => run("connect", async () => { await api("POST", `/projects/${id}/graph/edges`, { source_id, target_id, kind: "uses" }); await refreshProject(id); }, "Dependency added");
  const shown = (["confirmed", "pending", "unclear", "missing", "contradiction", "suggested", "obsolete"] as NodeStatus[]).filter((s) => nodes.some((n) => n.status === s));
  return (
    <>
      <PageHeader title="Project map" actions={data?.generated && <Button variant="outline" onClick={() => setForm("new")}><Plus size={16} />Add component</Button>}>What the project is made of, and what depends on what. It updates when requirements change.</PageHeader>
      <Loaded data={data} error={error} retry={() => mutate()}>{(g) => !g.generated ? (
        <Empty title="No map yet" action={<Button busy={busy === "generate"} onClick={() => run("generate", async () => { await api("POST", `/projects/${id}/graph/generate`); await refreshProject(id); })}>Generate project map</Button>}>
          {reqs.some((r) => r.approval_status === "approved") ? "Your requirements become components. Usual parts of this kind of project are added as suggestions, and marked as such." : "You can generate it now, but nothing is approved yet, so nothing on the map will be confirmed."}
        </Empty>
      ) : (
        <div className={`grid items-start gap-5 ${node ? "lg:grid-cols-[minmax(0,1fr)_20rem]" : ""}`}>
          <div className="min-w-0">
            <ProjectMap nodes={nodes} edges={edges} selected={selected} onSelect={setSelected} onMove={move} onConnect={connect} />
            <div className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-2 text-sm text-muted">{shown.map((s) => <Badge key={s} tone={s}>{NODE_LABEL[s]}</Badge>)}<span>An arrow points to what a component depends on: solid is required, dashed is used.</span></div>
          </div>
          {node ? <Details key={node.id} projectId={id} graph={g} node={node} reqs={reqs} onSelect={setSelected} onEdit={() => setForm("edit")} /> : (
            <section className="card p-5"><h2 className="text-base">All components</h2><p className="mt-1 text-sm text-muted">Select one here or on the map to see its source, approval and dependencies. Drag to rearrange, or drag from one component’s right edge to another’s left edge to link them.</p>
              <ul className="mt-4 grid gap-x-6 sm:grid-cols-2 lg:grid-cols-3">{g.nodes.map((n) => <li key={n.id}><button onClick={() => setSelected(n.id)} className="flex w-full items-center justify-between gap-2 rounded-lg px-2 py-1.5 text-left text-sm hover:bg-ink/5"><span>{n.label}</span><Badge tone={n.status}>{NODE_LABEL[n.status]}</Badge></button></li>)}</ul></section>
          )}
        </div>
      )}</Loaded>
      <Dialog title={form === "edit" ? "Edit component" : "Add a component"} open={!!form} onClose={() => setForm(null)}><NodeForm projectId={id} node={form === "edit" ? node : undefined} groups={groups} done={() => setForm(null)} /></Dialog>
    </>
  );
}
