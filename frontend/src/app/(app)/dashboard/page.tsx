"use client";
import { ArrowRight, Plus } from "lucide-react";
import Link from "next/link";
import { Badge, Empty, LinkButton, Loaded, PageHeader, Sample } from "@/components/ui";
import { useApi } from "@/lib/api";
import { ago, plural, TYPE_NAMES } from "@/lib/format";
import type { Dashboard, Project } from "@/lib/types";

/** Share of requirements in each state, in the same colours used everywhere else. */
function StateBar({ p }: { p: Project }) {
  const c = p.counts;
  const parts = [["Approved", c.approved, "bg-confirmed"], ["Confirmed, not approved", c.pending, "bg-pending"], ["Unclear", c.unclear, "bg-unclear"], ["Contradiction", c.contradiction, "bg-conflict"], ["Missing", c.missing, "bg-faint"]] as const;
  const shown = parts.filter(([, n]) => n > 0);
  return (
    <div>
      <div className="flex h-2 gap-0.5 overflow-hidden rounded-full" aria-hidden>{shown.map(([name, n, tone]) => <span key={name} className={tone} style={{ flexGrow: n }} />)}</div>
      <p className="mt-2 flex flex-wrap gap-x-3.5 gap-y-0.5 text-sm text-muted">{shown.map(([name, n, tone]) => <span key={name} className="inline-flex items-center gap-1.5"><i className={`size-2 rounded-full ${tone}`} aria-hidden />{n} {name.toLowerCase()}</span>)}</p>
    </div>
  );
}

export default function DashboardPage() {
  const { data, error, mutate } = useApi<Dashboard>("/dashboard");
  return (
    <>
      <PageHeader title="Dashboard" actions={<LinkButton href="/projects/new"><Plus size={16} />New project</LinkButton>} />
      <Loaded data={data} error={error} retry={() => mutate()}>{(d) => (
        <>
          <dl className="card grid grid-cols-2 divide-line max-lg:[&>*:nth-child(n+3)]:border-t lg:grid-cols-4 lg:divide-x">
            {([["Total projects", d.total_projects], ["Pending approvals", d.pending_approvals], ["Confirmed requirements", d.confirmed_requirements], ["Unresolved risks", d.unresolved_risks]] as const).map(([label, n]) => (
              <div key={label} className="border-line px-5 py-4"><dt className="text-sm text-muted">{label}</dt><dd className="mt-0.5 text-3xl font-semibold tabular-nums tracking-tight">{n}</dd></div>
            ))}
          </dl>
          <div className="mt-8 grid gap-8 lg:grid-cols-[1.7fr_1fr]">
            <section aria-labelledby="projects">
              <h2 id="projects" className="mb-3 text-lg">Projects</h2>
              {d.projects.length === 0 ? <Empty title="No projects yet" action={<LinkButton href="/projects/new">Create your first project</LinkButton>}>Paste a client’s message and BriefReady will sort what is clear from what is not.</Empty> : (
                <ul className="space-y-3">{d.projects.map((p) => (
                  <li key={p.id}><Link href={`/projects/${p.id}`} className="card group block p-5 transition-colors hover:border-faint">
                    <div className="mb-3 flex items-start justify-between gap-4">
                      <div><h3 className="text-base">{p.name}</h3><p className="text-sm text-muted">{TYPE_NAMES[p.project_type]}{p.client_name && ` for ${p.client_name}`}, updated {ago(p.updated_at)}</p></div>
                      <ArrowRight size={18} className="mt-1 shrink-0 text-faint transition-transform group-hover:translate-x-0.5 group-hover:text-ink" aria-hidden />
                    </div>
                    <StateBar p={p} />
                    <div className="mt-3 flex flex-wrap gap-1.5">{p.is_sample && <Sample />}{p.draft_changes > 0 && <Badge tone="pending">{plural(p.draft_changes, "change")} to review</Badge>}{p.counts.open_risks > 0 && <Badge tone="high">{plural(p.counts.open_risks, "risk")}</Badge>}</div>
                  </Link></li>
                ))}</ul>
              )}
            </section>
            <section aria-labelledby="activity">
              <h2 id="activity" className="mb-3 text-lg">Recent activity</h2>
              {d.activity.length === 0 ? <p className="text-muted">Your team’s work will appear here.</p> : (
                <ol className="space-y-3.5 border-l border-line pl-4">{d.activity.map((a) => (
                  <li key={a.id} className="text-sm"><Link href={`/projects/${a.project_id}/history`} className="hover:underline">{a.message}</Link><p className="text-xs text-muted">{a.project_name}, {ago(a.created_at)}</p></li>
                ))}</ol>
              )}
            </section>
          </div>
        </>
      )}</Loaded>
    </>
  );
}
