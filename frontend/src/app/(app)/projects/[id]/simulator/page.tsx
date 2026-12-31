"use client";
import { Loader2, SendHorizontal, Trash2 } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { useProjectId } from "@/components/shell";
import { Badge, Button, CATEGORY_LABEL, CopyButton, Empty, EngineTag, LinkButton, Loaded, Notice, PageHeader, Simulated, useAction } from "@/components/ui";
import { api, refreshProject, useApi } from "@/lib/api";
import { when } from "@/lib/format";
import type { Requirement, SimSession } from "@/lib/types";

const List = ({ title, items, empty }: { title: string; items: string[]; empty: string }) => (
  <div><h3 className="text-base">{title}</h3>{items.length ? <ul className="mt-1.5 list-disc space-y-1 pl-5 text-sm marker:text-faint">{items.map((x) => <li key={x}>{x}</li>)}</ul> : <p className="mt-1 text-sm text-muted">{empty}</p>}</div>
);

function Report({ s, reqs, projectId }: { s: SimSession; reqs: Requirement[]; projectId: string }) {
  const r = s.report!;
  const name = (ref: string) => { const q = reqs.find((x) => x.ref === ref); return q ? `${ref} ${q.title}` : ref; };
  return (
    <section aria-labelledby="report" className="card mt-5 p-6">
      <div className="mb-5 flex flex-wrap items-center gap-2"><h2 id="report" className="mr-2 text-xl">Your meeting report</h2><EngineTag engine={s.engine} /></div>
      <div className="grid gap-x-10 gap-y-6 sm:grid-cols-2">
        <List title={`You asked about (${r.addressed.length})`} items={r.addressed.map(name)} empty="None of the open items came up." />
        <List title={`You missed (${r.missed.length})`} items={r.missed.map(name)} empty="Nothing important was missed." />
        <List title="Still uncertain" items={r.uncertainties} empty="Nothing noted." />
        <List title="Ask the real client" items={r.suggested_questions} empty="No open questions." />
      </div>
      <div className="mt-6 rounded-lg border border-line bg-paper p-4">
        <div className="mb-2 flex flex-wrap items-center justify-between gap-2"><h3 className="text-base">Message to send to your client</h3><CopyButton text={r.clarification_message} label="Copy message" /></div>
        <p className="whitespace-pre-wrap text-sm">{r.clarification_message}</p>
      </div>
      <div className="mt-5 flex flex-wrap items-center gap-3"><LinkButton href={`/projects/${projectId}/answers`}>Record the real answers</LinkButton><p className="text-sm text-muted">Nothing from this practice was added to your project.</p></div>
    </section>
  );
}

export default function SimulatorPage() {
  const id = useProjectId();
  const base = `/projects/${id}/simulator`;
  const { data, error, mutate } = useApi<SimSession[]>(base);
  const { data: reqs = [] } = useApi<Requirement[]>(`/projects/${id}/requirements`);
  const [chosen, setChosen] = useState<string | null>(null);
  const [text, setText] = useState("");
  const [sending, setSending] = useState<string | null>(null);
  const { busy, run } = useAction();
  const log = useRef<HTMLDivElement>(null);
  const s = data?.find((x) => x.id === chosen) ?? data?.[0];
  const count = (s?.messages.length ?? 0) + (sending ? 1 : 0);
  useEffect(() => { log.current?.scrollTo({ top: log.current.scrollHeight }); }, [count, s?.id]);

  const put = (next: SimSession) => mutate((rows = []) => (rows.some((r) => r.id === next.id) ? rows.map((r) => (r.id === next.id ? next : r)) : [next, ...rows]), { revalidate: false });
  const start = () => run("start", async () => { const next = await api<SimSession>("POST", base); await put(next); setChosen(next.id); });
  const ask = async (question: string) => {
    const q = question.trim();
    if (!q || !s || sending) return;
    setSending(q); setText("");
    const ok = await run("ask", async () => put(await api<SimSession>("POST", `${base}/${s.id}/messages`, { text: q })));
    if (!ok) setText(q);
    setSending(null);
  };
  const end = () => run("end", async () => { await put(await api<SimSession>("POST", `${base}/${s!.id}/end`)); await refreshProject(id); });
  const remove = () => run("delete", async () => { await api("DELETE", `${base}/${s!.id}`); setChosen(null); await refreshProject(id); }, "Practice meeting deleted");

  const open = reqs.filter((r) => r.category !== "confirmed" && r.approval_status !== "rejected");
  const asked = new Set(s?.messages.flatMap((m) => m.topics));
  return (
    <>
      <PageHeader title="Client simulator" actions={!!data?.length && <Button busy={busy === "start"} onClick={start}>New practice meeting</Button>}>Practise the meeting before the real one. Replies are simulated and never become requirements.</PageHeader>
      <Loaded data={data} error={error} retry={() => mutate()}>{(rows) => !s ? (
        <Empty title="Rehearse the client call" action={<Button busy={busy === "start"} onClick={start}>Start practice meeting</Button>}>The simulated client knows the original message and nothing more. They will be friendly, a little vague, and honest about what they have not decided.</Empty>
      ) : (
        <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,1fr)_17rem]">
          <div>
            <section aria-label="Practice conversation" className="overflow-hidden rounded-xl border-2 border-dashed border-simulated/40 bg-card">
              <div className="flex flex-wrap items-center gap-2 border-b border-line bg-simulated-soft px-4 py-2.5 text-sm"><Simulated /><span className="text-simulated">Practice only. Not a real client.</span><span className="ml-auto"><EngineTag engine={s.engine} /></span></div>
              {s.notice && <div className="p-3"><Notice tone="warn">{s.notice}</Notice></div>}
              <div ref={log} aria-live="polite" className="h-[26rem] space-y-4 overflow-y-auto px-4 py-5 sm:px-6">
                {s.messages.map((m) => (
                  <div key={m.id} className={m.role === "developer" ? "ml-auto w-fit max-w-[85%]" : "w-fit max-w-[85%]"}>
                    <p className="mb-1 flex items-center gap-2 text-xs text-muted">{m.role === "developer" ? "You" : <>Client <Simulated /></>}</p>
                    <p className={`whitespace-pre-wrap rounded-xl px-3.5 py-2.5 ${m.role === "developer" ? "bg-ink text-white" : "border border-line bg-paper"}`}>{m.body}</p>
                  </div>
                ))}
                {sending && <><p className="ml-auto w-fit max-w-[85%] rounded-xl bg-ink px-3.5 py-2.5 text-white opacity-70">{sending}</p><p className="flex items-center gap-2 text-sm text-muted"><Loader2 size={14} className="animate-spin" aria-hidden />The simulated client is thinking</p></>}
              </div>
              {s.ended_at ? <p className="border-t border-line px-4 py-3 text-sm text-muted">This meeting ended {when(s.ended_at)}.</p> : (
                <form className="flex gap-2 border-t border-line p-3" onSubmit={(e) => { e.preventDefault(); ask(text); }}>
                  <input aria-label="Your question" value={text} onChange={(e) => setText(e.target.value)} maxLength={2000} placeholder="Ask your client something" className="field" />
                  <Button type="submit" disabled={!text.trim() || !!sending} aria-label="Send"><SendHorizontal size={16} /></Button>
                </form>
              )}
            </section>
            {!s.ended_at && <div className="mt-3 flex flex-wrap items-center gap-3"><Button variant="outline" busy={busy === "end"} disabled={s.messages.length < 3 || !!sending} onClick={end}>End meeting and see report</Button>{s.messages.length < 3 && <span className="text-sm text-muted">Ask at least one question first.</span>}</div>}
            {s.report && <Report s={s} reqs={reqs} projectId={id} />}
          </div>
          <aside className="space-y-6">
            {!s.ended_at && <section><h2 className="mb-2 text-base">Open items</h2><ul className="space-y-1">{open.map((r) => (
              <li key={r.id}><button disabled={!!sending} onClick={() => setText(r.question)} title="Use the suggested question" className="flex w-full items-center gap-2 rounded-lg px-2 py-1.5 text-left text-sm hover:bg-ink/5"><Badge tone={r.category}>{CATEGORY_LABEL[r.category].split(" ").pop()}</Badge><span className={`flex-1 ${asked.has(r.ref) ? "text-muted line-through" : ""}`}>{r.title}</span></button></li>
            ))}</ul><p className="mt-2 px-2 text-sm text-muted">Select one to use its suggested question.</p></section>}
            <section><h2 className="mb-2 text-base">Practice meetings</h2><ul className="space-y-1">{rows.map((x) => <li key={x.id}><button aria-current={x.id === s.id} onClick={() => setChosen(x.id)} className={`w-full rounded-lg px-2 py-1.5 text-left text-sm ${x.id === s.id ? "bg-ink/[0.07] font-medium" : "text-muted hover:bg-ink/5"}`}>{when(x.created_at)}<span className="block text-xs font-normal text-muted">{x.ended_at ? "Finished" : "In progress"}</span></button></li>)}</ul>
              <Button small variant="ghost" className="mt-2" busy={busy === "delete"} onClick={remove}><Trash2 size={14} />Delete this meeting</Button></section>
          </aside>
        </div>
      )}</Loaded>
    </>
  );
}
