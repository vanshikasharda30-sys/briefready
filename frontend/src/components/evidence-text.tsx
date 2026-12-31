import { segments } from "@/lib/format";
import type { Requirement } from "@/lib/types";

/** The client's message with every quoted passage highlighted. */
export function EvidenceText({ body, documentId, requirements, active, onPick }: {
  body: string; documentId: string; requirements: Requirement[]; active: string | null; onPick: (id: string) => void;
}) {
  const marks = requirements.filter((r) => r.approval_status !== "rejected").flatMap((r) => r.sources.filter((s) => s.document_id === documentId).map((s) => ({ id: r.id, start: s.start, end: s.end })));
  return (
    <p className="whitespace-pre-wrap break-words leading-8">
      {segments(body, marks).map((s, i) => {
        if (!s.ids.length) return <span key={i}>{s.text}</span>;
        const on = active !== null && s.ids.includes(active);
        const names = requirements.filter((r) => s.ids.includes(r.id)).map((r) => r.title).join(", ");
        // Overlapping passages cycle through their requirements.
        const pick = () => onPick(s.ids[(s.ids.indexOf(active ?? "") + 1) % s.ids.length]);
        // A real <button> cannot wrap across lines like text does.
        return <mark key={i} role="button" tabIndex={0} title={`Supports: ${names}`} aria-pressed={on} onClick={pick} onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); pick(); } }}
          className={`cursor-pointer text-ink box-decoration-clone py-0.5 transition-colors ${on ? "bg-mark" : "bg-mark-soft hover:bg-mark/70"}`}>{s.text}</mark>;
      })}
    </p>
  );
}
