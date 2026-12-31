"use client";
import { ArrowRight } from "lucide-react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";
import { ChannelSelect, RealClientCheck } from "@/components/answer-dialog";
import { useProjectId } from "@/components/shell";
import { Badge, Button, Empty, Field, LinkButton, Loaded, Notice, PageHeader, Quote, useAction } from "@/components/ui";
import { api, refreshProject, useApi } from "@/lib/api";
import { ago, plural } from "@/lib/format";
import type { Change, Channel, Project, Requirement } from "@/lib/types";

function NewChange({ projectId, approved }: { projectId: string; approved: Requirement[] }) {
  const router = useRouter();
  const preset = useSearchParams().get("requirement");
  const [rid, setRid] = useState(approved.find((r) => r.id === preset)?.id ?? approved.find((r) => r.capability === "payment_gateway")?.id ?? approved[0].id);
  const [text, setText] = useState("");
  const [basis, setBasis] = useState<"what_if" | "client">("what_if");
  const [channel, setChannel] = useState<Channel>("call");
  const [real, setReal] = useState(false);
  const { busy, error, run } = useAction();
  const req = approved.find((r) => r.id === rid)!;
  const now = req.sources.findLast((s) => !s.superseded);
  const submit = (e: React.FormEvent) => {
    e.preventDefault();
    run("analyse", async () => {
      const c = await api<Change>("POST", `/projects/${projectId}/changes`, { requirement_id: rid, new_text: text, from_real_client: basis === "client", channel });
      await refreshProject(projectId); router.push(`/projects/${projectId}/changes/${c.id}`);
    });
  };
  return (
    <form onSubmit={submit} className="card space-y-5 p-6">
      <h2 className="text-lg">Analyse a change</h2>
      {error && <Notice tone="error">{error}</Notice>}
      <Field label="Approved requirement">{(id) => <select id={id} value={rid} onChange={(e) => setRid(e.target.value)} className="field">{approved.map((r) => <option key={r.id} value={r.id}>{r.ref} {r.title}</option>)}</select>}</Field>
      <div><p className="mb-1 text-sm font-medium">Current decision</p>{now ? <Quote>{now.quote}</Quote> : <p>{req.description}</p>}</div>
      <Field label="New decision">{(id) => <textarea id={id} rows={3} required maxLength={4000} value={text} onChange={(e) => setText(e.target.value)} className="field" placeholder="Customers place orders through WhatsApp." />}</Field>
      <fieldset className="space-y-2"><legend className="mb-1.5 text-sm font-medium">Where does this come from?</legend>
        <label className="flex items-start gap-3 text-sm"><input type="radio" name="basis" checked={basis === "what_if"} onChange={() => setBasis("what_if")} className="mt-0.5 size-4" /><span><span className="font-medium">What if?</span> <span className="text-muted">Explore the impact. It cannot be applied until the client confirms.</span></span></label>
        <label className="flex items-start gap-3 text-sm"><input type="radio" name="basis" checked={basis === "client"} onChange={() => setBasis("client")} className="mt-0.5 size-4" /><span><span className="font-medium">The client decided this.</span> <span className="text-muted">Write the new decision in their words.</span></span></label>
      </fieldset>
      {basis === "client" && <div className="space-y-4 rounded-lg bg-paper p-4"><Field label="How they told you">{(id) => <ChannelSelect id={id} value={channel} onChange={setChannel} />}</Field><RealClientCheck checked={real} onChange={setReal} /></div>}
      <Button type="submit" busy={busy === "analyse"} disabled={!text.trim() || (basis === "client" && !real)}>Analyse impact</Button>
    </form>
  );
}

export default function ChangesPage() {
  const id = useProjectId();
  const { data: project } = useApi<Project>(`/projects/${id}`);
  const { data: reqs, error, mutate } = useApi<Requirement[]>(`/projects/${id}/requirements`);
  const { data: changes } = useApi<Change[]>(`/projects/${id}/changes`);
  const approved = reqs?.filter((r) => r.approval_status === "approved") ?? [];
  return (
    <>
      <PageHeader title="Change impact">Change one decision and see everything it touches. Nothing in the project moves until you approve it.</PageHeader>
      <Loaded data={reqs && project ? reqs : undefined} error={error} retry={() => mutate()}>{() => (
        <div className="grid items-start gap-8 lg:grid-cols-[1.2fr_1fr]">
          {approved.length === 0 ? <Empty title="Approve a requirement first" action={<LinkButton href={`/projects/${id}/requirements`}>Review requirements</LinkButton>}>Impact analysis compares a new decision with one you have already approved.</Empty>
            : !project!.map_generated_at ? <Empty title="Generate the project map first" action={<LinkButton href={`/projects/${id}/map`}>Go to the project map</LinkButton>}>The analysis follows the dependencies in your map.</Empty>
            : <Suspense><NewChange projectId={id} approved={approved} /></Suspense>}
          <section><h2 className="mb-3 text-lg">Changes</h2>
            {!changes?.length ? <p className="text-muted">Analysed changes are kept here, including the ones you reject.</p> : (
              <ul className="space-y-3">{changes.map((c) => <li key={c.id}><Link href={`/projects/${id}/changes/${c.id}`} className="card group block p-4 hover:border-faint">
                <div className="mb-1.5 flex flex-wrap gap-1.5"><Badge tone={c.status === "applied" ? "approved" : c.status === "rejected" ? "rejected" : "pending"}>{{ applied: "Applied", rejected: "Rejected", draft: "To review" }[c.status]}</Badge>{c.is_what_if && <Badge tone="suggested">What if</Badge>}{c.is_stale && <Badge tone="unclear">Out of date</Badge>}</div>
                <p className="text-sm text-muted">{c.old_text}</p><p className="flex items-center gap-2 font-medium"><ArrowRight size={15} aria-hidden />{c.new_text}</p>
                <p className="mt-1 text-sm text-muted">{plural(c.impacts.length, "component")}, {ago(c.created_at)}</p>
              </Link></li>)}</ul>
            )}
          </section>
        </div>
      )}</Loaded>
    </>
  );
}
