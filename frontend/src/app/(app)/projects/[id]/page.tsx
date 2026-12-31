"use client";
import { Check } from "lucide-react";
import Link from "next/link";
import { useProjectId } from "@/components/shell";
import { EngineTag, LinkButton, Loaded, Notice, PageHeader } from "@/components/ui";
import { useApi } from "@/lib/api";
import { plural, TYPE_NAMES } from "@/lib/format";
import type { Project } from "@/lib/types";

function stepsFor(p: Project) {
  const open = p.counts.unclear + p.counts.missing + p.counts.contradiction;
  return [
    { href: "requirements", title: "Review requirements", done: p.counts.approved > 0, note: p.counts.pending ? `${plural(p.counts.pending, "confirmed requirement")} waiting for your approval` : `${p.counts.approved} approved, ${open} still open` },
    { href: "simulator", title: "Practise the client call", done: p.simulations > 0, note: p.simulations ? plural(p.simulations, "practice meeting") : `Rehearse your questions about ${plural(open, "open item")}` },
    { href: "answers", title: "Record real answers", done: p.answers > 0, note: p.answers ? `${plural(p.answers, "answer")} recorded` : "Enter what the client actually said" },
    { href: "map", title: "Build the project map", done: !!p.map_generated_at, note: p.map_generated_at ? "Updates itself when requirements change" : "Turn requirements into components and dependencies" },
    { href: "changes", title: "Check the impact of a change", done: p.applied_changes > 0, note: p.draft_changes ? `${plural(p.draft_changes, "change")} waiting for review` : p.applied_changes ? `${plural(p.applied_changes, "change")} applied` : "See what one new decision affects" },
    { href: "risks", title: "Work through the risks", done: p.counts.open_risks === 0, note: p.counts.open_risks ? `${plural(p.counts.open_risks, "risk")} unresolved` : "Nothing unresolved" },
  ];
}

export default function Overview() {
  const id = useProjectId();
  const { data, error, mutate } = useApi<Project>(`/projects/${id}`);
  return <Loaded data={data} error={error} retry={() => mutate()}>{(p) => {
    const steps = stepsFor(p);
    const next = steps.findIndex((s) => !s.done);
    return (
      <>
        <PageHeader title={p.name} actions={<LinkButton href={`/projects/${id}/export`} variant="outline">Export specification</LinkButton>}>
          <span className="flex flex-wrap items-center gap-2">{TYPE_NAMES[p.project_type]}{p.client_name && ` for ${p.client_name}`} <EngineTag engine={p.analysis_engine} /></span>
        </PageHeader>
        {p.analysis_notice && <div className="mb-5"><Notice tone="warn">{p.analysis_notice}</Notice></div>}
        <ol className="card divide-y divide-line">
          {steps.map((s, i) => (
            <li key={s.href}><Link href={`/projects/${id}/${s.href}`} className={`flex items-center gap-4 px-5 py-4 hover:bg-paper ${i === next ? "bg-mark-soft/50" : ""}`}>
              <span className={`grid size-7 shrink-0 place-items-center rounded-full text-sm font-semibold ${s.done ? "bg-confirmed text-white" : i === next ? "bg-ink text-white" : "border border-line text-muted"}`}>{s.done ? <Check size={15} aria-label="Done" /> : i + 1}</span>
              <span className="min-w-0 flex-1"><span className="block font-medium">{s.title}</span><span className="block text-sm text-muted">{s.note}</span></span>
              {i === next && <span className="text-sm font-medium">Next</span>}
            </Link></li>
          ))}
        </ol>
      </>
    );
  }}</Loaded>;
}
