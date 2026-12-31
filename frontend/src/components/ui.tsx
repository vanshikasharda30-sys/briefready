"use client";
import { AlertCircle, Check, Copy, Loader2, X } from "lucide-react";
import Link from "next/link";
import { createContext, useCallback, useContext, useEffect, useId, useRef, useState, type ReactNode } from "react";
import { ApiError, messageOf } from "@/lib/api";
import { engineName } from "@/lib/format";
import type { Approval, NodeStatus, Severity } from "@/lib/types";

const VARIANTS = {
  primary: "bg-ink text-white hover:bg-ink-soft",
  mark: "bg-mark text-ink hover:bg-[#ffe11f]",
  outline: "border border-line bg-card text-ink hover:border-faint hover:bg-paper",
  ghost: "text-muted hover:bg-ink/5 hover:text-ink",
  danger: "border border-line bg-card text-conflict hover:border-conflict hover:bg-conflict-soft",
};
type Variant = keyof typeof VARIANTS;
const buttonClass = (variant: Variant, small?: boolean, extra = "") =>
  `inline-flex shrink-0 items-center justify-center gap-1.5 whitespace-nowrap rounded-lg font-medium transition-colors disabled:cursor-not-allowed disabled:opacity-50 ${small ? "min-h-8 px-2.5 text-[0.8125rem]" : "min-h-10 px-4"} ${VARIANTS[variant]} ${extra}`;

export function Button({ variant = "primary", small, busy, children, className, disabled, type = "button", ...rest }:
  React.ButtonHTMLAttributes<HTMLButtonElement> & { variant?: Variant; small?: boolean; busy?: boolean }) {
  return (
    <button type={type} disabled={disabled || busy} aria-busy={busy || undefined} className={buttonClass(variant, small, className)} {...rest}>
      {busy && <Loader2 size={15} className="animate-spin" aria-hidden />}{children}
    </button>
  );
}
export function LinkButton({ variant = "primary", small, className, ...rest }: React.ComponentProps<typeof Link> & { variant?: Variant; small?: boolean }) {
  return <Link className={buttonClass(variant, small, className)} {...rest} />;
}

const TONES: Record<string, string> = {
  confirmed: "bg-confirmed-soft text-confirmed", approved: "bg-confirmed text-white", pending: "bg-pending-soft text-pending",
  unclear: "bg-unclear-soft text-unclear", missing: "bg-missing-soft text-missing", contradiction: "bg-conflict-soft text-conflict",
  rejected: "bg-missing-soft text-muted line-through", suggested: "border border-dashed border-faint text-muted", obsolete: "bg-missing-soft text-muted line-through",
  simulated: "border border-dashed border-simulated bg-simulated-soft text-simulated", sample: "bg-ink text-mark", scope: "bg-conflict-soft text-conflict",
  low: "bg-missing-soft text-missing", medium: "bg-unclear-soft text-unclear", high: "bg-conflict-soft text-conflict", critical: "bg-conflict text-white",
  neutral: "bg-ink/5 text-muted",
};
export function Badge({ tone, children, title }: { tone: string; children: ReactNode; title?: string }) {
  return <span title={title} className={`inline-flex items-center gap-1 whitespace-nowrap rounded-md px-1.5 py-0.5 text-xs font-medium ${TONES[tone] ?? TONES.neutral}`}>{children}</span>;
}
export const CATEGORY_LABEL: Record<string, string> = { confirmed: "Confirmed", unclear: "Unclear", missing: "Missing", contradiction: "Potential contradiction" };
export const NODE_LABEL: Record<NodeStatus, string> = {
  confirmed: "Confirmed", pending: "Awaiting approval", unclear: "Unclear", missing: "Missing", contradiction: "Contradiction", suggested: "Suggestion", obsolete: "Obsolete",
};
export const APPROVAL_LABEL: Record<Approval, string> = { approved: "Approved", pending: "Not approved", rejected: "Rejected" };
export const SEVERITY_LABEL: Record<Severity, string> = { low: "Low", medium: "Medium", high: "High", critical: "Critical" };

export const Simulated = () => <Badge tone="simulated">SIMULATED</Badge>;
export const Sample = () => <Badge tone="sample" title="Invented example data, not a real client">Sample data</Badge>;
export const EngineTag = ({ engine }: { engine: string }) => (
  <Badge tone={engine.startsWith("openai:") ? "pending" : "neutral"} title={engine.startsWith("openai:") ? "Produced by OpenAI" : "Produced by fixed rules, not by a live AI model"}>{engineName(engine)}</Badge>
);

export function Quote({ children, muted }: { children: ReactNode; muted?: boolean }) {
  return <q className={`text-sm leading-7 [quotes:'“'_'”'] ${muted ? "text-muted line-through decoration-faint" : "quote"}`}>{children}</q>;
}

export function Notice({ tone = "info", children, action }: { tone?: "info" | "warn" | "error"; children: ReactNode; action?: ReactNode }) {
  const look = { info: "border-line bg-card text-ink", warn: "border-unclear/30 bg-unclear-soft text-unclear", error: "border-conflict/30 bg-conflict-soft text-conflict" }[tone];
  return (
    <div role={tone === "error" ? "alert" : undefined} className={`flex flex-wrap items-center gap-x-3 gap-y-2 rounded-lg border px-3.5 py-2.5 text-sm ${look}`}>
      <AlertCircle size={16} className="shrink-0" aria-hidden /><div className="min-w-0 flex-1 basis-52">{children}</div>{action}
    </div>
  );
}

export function PageHeader({ title, children, actions }: { title: string; children?: ReactNode; actions?: ReactNode }) {
  return (
    <header className="mb-6 flex flex-wrap items-end justify-between gap-x-6 gap-y-3">
      <div className="min-w-0 max-w-2xl"><h1 className="text-[1.65rem] leading-tight">{title}</h1>{children && <div className="mt-1.5 text-muted">{children}</div>}</div>
      {actions && <div className="flex flex-wrap gap-2">{actions}</div>}
    </header>
  );
}

export function Empty({ title, children, action }: { title: string; children: ReactNode; action?: ReactNode }) {
  return (
    <div className="rounded-xl border border-dashed border-faint/60 px-6 py-12 text-center">
      <h2 className="text-lg">{title}</h2><p className="mx-auto mt-1.5 max-w-md text-muted">{children}</p>{action && <div className="mt-5 flex justify-center">{action}</div>}
    </div>
  );
}

export function Skeleton({ rows = 3 }: { rows?: number }) {
  return (
    <div role="status" aria-label="Loading" className="space-y-3">
      {Array.from({ length: rows }, (_, i) => <div key={i} className="h-24 animate-pulse rounded-xl bg-ink/[0.06]" />)}
    </div>
  );
}

/** Loading, error and content for one request. */
export function Loaded<T>({ data, error, retry, rows, children }: { data?: T; error?: ApiError; retry?: () => void; rows?: number; children: (data: T) => ReactNode }) {
  if (data !== undefined) return <>{children(data)}</>;
  if (error) return <Notice tone="error" action={retry && <Button small variant="outline" onClick={retry}>Try again</Button>}>{error.message}</Notice>;
  return <Skeleton rows={rows} />;
}

export function Field({ label, hint, children }: { label: string; hint?: ReactNode; children: (id: string) => ReactNode }) {
  const id = useId();
  return <div><label htmlFor={id} className="mb-1.5 block text-sm font-medium">{label}</label>{children(id)}{hint && <p className="mt-1.5 text-sm text-muted">{hint}</p>}</div>;
}

export function Dialog({ title, open, onClose, children }: { title: string; open: boolean; onClose: () => void; children: ReactNode }) {
  const ref = useRef<HTMLDialogElement>(null);
  const id = useId();
  useEffect(() => {
    const d = ref.current;
    if (open && d && !d.open) d.showModal();
    if (!open && d?.open) d.close();
  }, [open]);
  return (
    <dialog ref={ref} aria-labelledby={id} onClose={onClose} onClick={(e) => e.target === ref.current && onClose()}
      className="w-[min(34rem,calc(100vw-2rem))] rounded-2xl bg-card p-0 text-ink shadow-lift backdrop:bg-ink/40">
      {open && (
        <div className="p-6">
          <div className="mb-4 flex items-start justify-between gap-4">
            <h2 id={id} className="text-xl">{title}</h2>
            <button type="button" aria-label="Close" onClick={onClose} className="-m-2 rounded-lg p-2 text-muted hover:bg-ink/5 hover:text-ink"><X size={18} /></button>
          </div>
          {children}
        </div>
      )}
    </dialog>
  );
}

export function CopyButton({ text, label = "Copy" }: { text: string; label?: string }) {
  const [state, setState] = useState<"idle" | "done" | "failed">("idle");
  const copy = async () => {
    try { await navigator.clipboard.writeText(text); setState("done"); } catch { setState("failed"); }
    setTimeout(() => setState("idle"), 2500);
  };
  return <Button small variant="outline" onClick={copy}>{state === "done" ? <Check size={14} /> : <Copy size={14} />}{state === "done" ? "Copied" : state === "failed" ? "Select the text to copy" : label}</Button>;
}

/** Runs one action at a time and shows what went wrong. */
export function useAction() {
  const toast = useToast();
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const run = useCallback(async (key: string, action: () => Promise<unknown>, done?: string) => {
    setBusy(key); setError(null);
    try { await action(); if (done) toast(done); return true; }
    catch (e) { const m = messageOf(e); setError(m); toast(m, true); return false; }
    finally { setBusy(null); }
  }, [toast]);
  return { busy, error, run, clear: () => setError(null) };
}

const ToastContext = createContext<(message: string, isError?: boolean) => void>(() => {});
export const useToast = () => useContext(ToastContext);
export function ToastProvider({ children }: { children: ReactNode }) {
  const [toast, setToast] = useState<{ message: string; error: boolean; id: number } | null>(null);
  const show = useCallback((message: string, error = false) => setToast({ message, error, id: Date.now() }), []);
  useEffect(() => {
    if (!toast) return;
    const t = setTimeout(() => setToast(null), toast.error ? 8000 : 4000);
    return () => clearTimeout(t);
  }, [toast]);
  return (
    <ToastContext.Provider value={show}>
      {children}
      <div aria-live="polite" className="pointer-events-none fixed inset-x-4 bottom-4 z-50 flex justify-center">
        {toast && (
          <div key={toast.id} className={`pointer-events-auto flex max-w-lg items-start gap-3 rounded-xl px-4 py-3 text-sm text-white shadow-lift ${toast.error ? "bg-conflict" : "bg-ink"}`}>
            <span>{toast.message}</span><button aria-label="Dismiss" onClick={() => setToast(null)} className="mt-0.5 opacity-70 hover:opacity-100"><X size={15} /></button>
          </div>
        )}
      </div>
    </ToastContext.Provider>
  );
}
