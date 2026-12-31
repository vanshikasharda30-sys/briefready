"use client";
import { ArrowRight } from "lucide-react";
import { useState } from "react";
import { useProjectId } from "@/components/shell";
import { Badge, Button, Dialog, Field, Loaded, Notice, PageHeader, useAction } from "@/components/ui";
import { api, refreshProject, useApi } from "@/lib/api";
import { when } from "@/lib/format";
import type { Activity, ApprovalRecord, Diff, DiffGroup, Version } from "@/lib/types";

const FIELD: Record<string, string> = { title: "Title", description: "Description", category: "Category", approval_status: "Approval", status: "Status", label: "Name", needs_review: "Needs review" };
const show = (v: unknown) => (typeof v === "boolean" ? (v ? "Yes" : "No") : String(v || "Empty"));

function Group({ title, g }: { title: string; g: DiffGroup }) {
  if (!g.added.length && !g.removed.length && !g.changed.length) return null;
  return (
    <div><h3 className="mb-2 text-base">{title}</h3><ul className="space-y-2 text-sm">
      {g.added.map((x) => <li key={x.key}><Badge tone="confirmed">Added</Badge> {x.name}</li>)}
      {g.removed.map((x) => <li key={x.key}><Badge tone="high">Removed</Badge> {x.name}</li>)}
      {g.changed.map((x) => <li key={x.key}><Badge tone="pending">Changed</Badge> <span className="font-medium">{x.name}</span>{x.changes.map((c) => <span key={c.field} className="mt-0.5 flex flex-wrap items-center gap-1.5 pl-3 text-muted">{FIELD[c.field] ?? c.field}: <span className="line-through">{show(c.before)}</span><ArrowRight size={12} aria-label="to" /><span className="text-ink">{show(c.after)}</span></span>)}</li>)}
    </ul></div>
  );
}

function Compare({ projectId, versions }: { projectId: string; versions: Version[] }) {
  const [pair, setPair] = useState<[number, number] | null>(null);
  const [before, after] = pair ?? [versions[1]?.number ?? versions[0].number, versions[0].number];
  const { data, error } = useApi<Diff>(before === after ? null : `/projects/${projectId}/versions/compare?before=${before}&after=${after}`);
  const same = data && ![data.requirements, data.components].some((g) => g.added.length + g.removed.length + g.changed.length) && !data.dependencies.added.length && !data.dependencies.removed.length;
  const pick = (label: string, value: number, set: (n: number) => void) => <select aria-label={label} value={value} onChange={(e) => set(Number(e.target.value))} className="field !w-auto max-w-full">{versions.map((v) => <option key={v.id} value={v.number}>Version {v.number}: {v.label}</option>)}</select>;
  return (
    <section className="card p-5"><h2 className="mb-3 text-lg">Compare versions</h2>
      <div className="mb-5 flex flex-wrap items-center gap-2">{pick("Earlier version", before, (n) => setPair([n, after]))}<ArrowRight size={16} className="text-faint" aria-hidden />{pick("Later version", after, (n) => setPair([before, n]))}</div>
      {before === after ? <p className="text-muted">{versions.length === 1 ? "There is only one version so far. Approve something or save a version to compare." : "Choose two different versions."}</p> : error ? <Notice tone="error">{error.message}</Notice> : !data ? <p role="status" className="text-muted">Comparing</p> : same ? <p className="text-muted">These versions are the same.</p> : (
        <div className="space-y-6"><Group title="Requirements" g={data.requirements} /><Group title="Components" g={data.components} />
          {(data.dependencies.added.length > 0 || data.dependencies.removed.length > 0) && <details><summary className="font-semibold">Dependencies: {data.dependencies.added.length} added, {data.dependencies.removed.length} removed</summary><ul className="mt-2 space-y-1 text-sm">{data.dependencies.added.map((d) => <li key={d}><Badge tone="confirmed">Added</Badge> {d}</li>)}{data.dependencies.removed.map((d) => <li key={d}><Badge tone="high">Removed</Badge> {d}</li>)}</ul></details>}
        </div>)}
    </section>
  );
}

export default function HistoryPage() {
  const id = useProjectId();
  const { data: versions, error, mutate } = useApi<Version[]>(`/projects/${id}/versions`);
  const { data: approvals } = useApi<ApprovalRecord[]>(`/projects/${id}/approvals`);
  const { data: activity } = useApi<Activity[]>(`/projects/${id}/activity`);
  const [saving, setSaving] = useState(false);
  const [label, setLabel] = useState("");
  const { busy, run } = useAction();
  return (
    <>
      <PageHeader title="History" actions={<Button variant="outline" onClick={() => setSaving(true)}>Save a version</Button>}>Versions are fixed snapshots. Every approval and change is on record.</PageHeader>
      <Loaded data={versions} error={error} retry={() => mutate()}>{(rows) => (
        <div className="grid items-start gap-8 lg:grid-cols-[1.4fr_1fr]">
          <div className="space-y-8"><Compare projectId={id} versions={rows} />
            <section><h2 className="mb-3 text-lg">Versions</h2><ol className="card divide-y divide-line">{rows.map((v) => <li key={v.id} className="flex gap-4 px-5 py-3.5"><span className="font-semibold tabular-nums text-faint">{v.number}</span><div><p className="font-medium">{v.label}</p>{v.summary && <p className="text-sm text-muted">{v.summary}</p>}<p className="text-xs text-muted">{when(v.created_at)}</p></div></li>)}</ol></section>
          </div>
          <div className="space-y-8">
            <section><h2 className="mb-3 text-lg">Approvals</h2>{!approvals?.length ? <p className="text-muted">Approvals and rejections will be listed here.</p> : <ol className="space-y-3 text-sm">{approvals.map((a) => <li key={a.id}><span className="capitalize"><Badge tone={a.to_status === "approved" || a.to_status === "applied" || a.to_status === "resolved" ? "confirmed" : "neutral"}>{a.to_status}</Badge></span> {a.entity_label}{a.note && <span className="block text-muted">{a.note}</span>}<span className="block text-xs text-muted">{when(a.created_at)}</span></li>)}</ol>}</section>
            <section><h2 className="mb-3 text-lg">Activity</h2><ol className="space-y-3 border-l border-line pl-4 text-sm">{activity?.map((a) => <li key={a.id}>{a.message}<span className="block text-xs text-muted">{when(a.created_at)}</span></li>)}</ol></section>
          </div>
        </div>
      )}</Loaded>
      <Dialog title="Save a version" open={saving} onClose={() => setSaving(false)}>
        <form className="space-y-4" onSubmit={(e) => { e.preventDefault(); run("save", async () => { await api("POST", `/projects/${id}/versions`, { label }); await refreshProject(id); setLabel(""); setSaving(false); }, "Version saved"); }}>
          <Field label="Name this version">{(fid) => <input id={fid} required maxLength={160} value={label} onChange={(e) => setLabel(e.target.value)} className="field" placeholder="Before the second call" />}</Field><Button type="submit" busy={busy === "save"} disabled={!label.trim()}>Save version</Button>
        </form>
      </Dialog>
    </>
  );
}
