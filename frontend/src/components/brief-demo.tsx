"use client";
import { useState } from "react";
import { Badge, CATEGORY_LABEL } from "./ui";

const PARTS: { text: string; id?: number }[] = [
  { text: "I need a " }, { text: "premium", id: 1 }, { text: " " }, { text: "e-commerce website for my clothing brand", id: 0 },
  { text: ". It should look " }, { text: "modern", id: 2 }, { text: " and be ready " }, { text: "as soon as possible", id: 3 }, { text: "." },
];
const FINDINGS = [
  { category: "confirmed", title: "E-commerce website for a clothing brand", body: "The client said this outright, so you can approve it.", ask: "Which products will you sell first, and who buys them?" },
  { category: "unclear", title: "Premium design", body: "“Premium” is subjective, so design approval may take many rounds.", ask: "Which two or three websites do you have in mind, and what do you like about them?" },
  { category: "unclear", title: "Modern appearance", body: "“Modern” describes a feeling, not a specification.", ask: "Is there a colour, layout or website that captures it?" },
  { category: "unclear", title: "Launch timeline", body: "Each side may imagine a different date.", ask: "What date do you have in mind, and what is driving it?" },
];

export function BriefDemo() {
  const [active, setActive] = useState(1);
  const f = FINDINGS[active];
  return (
    <div className="card overflow-hidden shadow-lift">
      <div className="px-6 pb-7 pt-6 sm:px-8">
        <p className="mb-3 text-sm text-muted">Example client message. Select a highlight.</p>
        <p className="text-xl leading-10 sm:text-2xl sm:leading-[2.9rem]">
          {PARTS.map((p, i) => p.id === undefined ? <span key={i}>{p.text}</span> : (
            <mark key={i} role="button" tabIndex={0} aria-pressed={active === p.id} onClick={() => setActive(p.id!)}
              onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); setActive(p.id!); } }}
              className={`cursor-pointer box-decoration-clone px-1 py-0.5 text-ink transition-colors ${active === p.id ? "bg-mark font-semibold" : "bg-mark-soft hover:bg-mark"}`}>{p.text}</mark>
          ))}
        </p>
      </div>
      <div aria-live="polite" className="min-h-48 border-t border-line bg-paper px-6 py-5 sm:px-8">
        <Badge tone={f.category}>{CATEGORY_LABEL[f.category]}</Badge>
        <p className="mt-2 text-lg font-semibold">{f.title}</p><p className="text-muted">{f.body}</p>
        <p className="mt-3 text-sm"><span className="font-medium">Ask:</span> {f.ask}</p>
      </div>
      <p className="border-t border-line px-6 py-3 text-sm text-muted sm:px-8">Never mentioned: budget, payment method, product catalogue, user accounts, delivery, refunds, exact deadline.</p>
    </div>
  );
}
