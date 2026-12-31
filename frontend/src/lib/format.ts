import type { Source } from "./types";

export const when = (iso: string) =>
  new Date(iso).toLocaleString(undefined, { day: "numeric", month: "short", hour: "numeric", minute: "2-digit" });

export function ago(iso: string, now = Date.now()): string {
  const minutes = Math.round((now - new Date(iso).getTime()) / 60000);
  if (minutes < 1) return "just now";
  if (minutes < 60) return `${minutes} min ago`;
  if (minutes < 60 * 24) return `${Math.round(minutes / 60)} h ago`;
  return new Date(iso).toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" });
}

export const plural = (n: number, one: string, many = `${one}s`) => `${n} ${n === 1 ? one : many}`;

export const engineName = (engine: string) => (engine.startsWith("openai:") ? `Live AI: ${engine.slice(7)}` : "Built-in rule engine");

export const TYPE_NAMES: Record<string, string> = {
  ecommerce: "Online shop", booking: "Booking platform", saas: "Web application", mobile: "Mobile app", website: "Website", general: "Project",
};

export interface Segment { text: string; ids: string[] }

/** Split text at every evidence boundary, so overlapping quotations can each be highlighted. */
export function segments(text: string, marks: (Pick<Source, "start" | "end"> & { id: string })[]): Segment[] {
  const cuts = [...new Set([0, text.length, ...marks.flatMap((m) => [m.start, m.end])])]
    .filter((c) => c >= 0 && c <= text.length).sort((a, b) => a - b);
  return cuts.slice(0, -1).map((start, i) => ({
    text: text.slice(start, cuts[i + 1]),
    ids: [...new Set(marks.filter((m) => m.start <= start && m.end >= cuts[i + 1]).map((m) => m.id))],
  }));
}
