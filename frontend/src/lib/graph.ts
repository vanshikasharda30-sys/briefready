import type { NodeStatus, Reach } from "./types";

export interface MapNode {
  id: string; label: string; group: string; status: NodeStatus; x: number; y: number;
  review?: boolean; reach?: Reach | null; obsolete?: boolean;
}
export interface MapEdge { id: string; source: string; target: string; kind: string; isNew?: boolean }

export const NODE_W = 196;
export const NODE_H = 72;

/** The labelled area behind each group, sized to its members. */
export function groupBoxes(nodes: MapNode[]) {
  const groups = new Map<string, MapNode[]>();
  for (const n of nodes) groups.set(n.group, [...(groups.get(n.group) ?? []), n]);
  return [...groups].map(([name, members]) => {
    const x = Math.min(...members.map((n) => n.x)) - 16, y = Math.min(...members.map((n) => n.y)) - 46;
    return { name, x, y, width: Math.max(...members.map((n) => n.x)) + NODE_W + 16 - x, height: Math.max(...members.map((n) => n.y)) + NODE_H + 16 - y };
  });
}
