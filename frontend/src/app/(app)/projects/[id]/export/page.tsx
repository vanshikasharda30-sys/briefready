"use client";
import { FileDown } from "lucide-react";
import { useState } from "react";
import { useProjectId } from "@/components/shell";
import { Button, Loaded, Notice, PageHeader, useAction } from "@/components/ui";
import { download, useApi } from "@/lib/api";
import { plural } from "@/lib/format";
import type { Project } from "@/lib/types";

export default function ExportPage() {
  const id = useProjectId();
  const { data, error, mutate } = useApi<Project>(`/projects/${id}`);
  const [options, setOptions] = useState({ open_items: true, risks: true, changes: true });
  const { busy, error: failed, run } = useAction();
  const save = (p: Project) => run("pdf", async () => {
    const blob = await download(`/projects/${id}/export.pdf?${new URLSearchParams(Object.entries(options).map(([k, v]) => [k, String(v)]))}`);
    const url = URL.createObjectURL(blob);
    const a = Object.assign(document.createElement("a"), { href: url, download: `${p.name.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "") || "project"}-specification.pdf` });
    document.body.append(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 10_000);
  }, "Specification downloaded");
  return (
    <>
      <PageHeader title="Export specification">A PDF you can send to the client or hand to your team.</PageHeader>
      <Loaded data={data} error={error} retry={() => mutate()}>{(p) => {
        const open = p.counts.requirements - p.counts.approved;
        const always = [["Original client message", ""], ["Approved requirements with the client’s words", String(p.counts.approved)], ["Components and dependencies", p.map_generated_at ? "" : "No map yet"]];
        const optional = [["open_items", "Open items and questions", plural(open, "item")], ["risks", "Unresolved risks", plural(p.counts.open_risks, "risk")], ["changes", "Approved changes", plural(p.applied_changes, "change")]] as const;
        return (
          <div className="max-w-xl space-y-4">
            {p.counts.approved === 0 && <Notice tone="warn">Nothing is approved yet, so the document will have no agreed scope.</Notice>}
            {failed && <Notice tone="error">{failed}</Notice>}
            <ul className="card divide-y divide-line">
              {always.map(([name, n]) => <li key={name} className="flex justify-between gap-4 px-5 py-3.5"><span>{name}</span><span className="tabular-nums text-muted">{n || "Included"}</span></li>)}
              {optional.map(([key, name, n]) => <li key={key}><label className="flex cursor-pointer items-center gap-3 px-5 py-3.5 hover:bg-paper"><input type="checkbox" className="size-4" checked={options[key]} onChange={(e) => setOptions({ ...options, [key]: e.target.checked })} /><span className="flex-1">{name}</span><span className="tabular-nums text-muted">{n}</span></label></li>)}
            </ul>
            <Button busy={busy === "pdf"} onClick={() => save(p)}><FileDown size={16} />{busy ? "Preparing PDF" : "Download PDF"}</Button>
            <p className="text-sm text-muted">Practice conversations are never included.</p>
          </div>
        );
      }}</Loaded>
    </>
  );
}
