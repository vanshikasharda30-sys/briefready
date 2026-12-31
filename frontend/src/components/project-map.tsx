"use client";
import "@xyflow/react/dist/style.css";
import { Background, Controls, Handle, MarkerType, Position, ReactFlow, useNodesState, useReactFlow, type Connection, type Edge, type Node, type NodeProps } from "@xyflow/react";
import { useEffect, useMemo, useRef } from "react";
import { groupBoxes, NODE_H, NODE_W, type MapEdge, type MapNode } from "@/lib/graph";
import { NODE_LABEL } from "./ui";

type CardNode = Node<{ n: MapNode }, "card">;
type AreaNode = Node<{ name: string }, "area">;

export const STATUS_STYLE: Record<string, string> = {
  confirmed: "border-confirmed bg-confirmed-soft", pending: "border-pending bg-pending-soft", unclear: "border-unclear bg-unclear-soft",
  missing: "border-faint bg-missing-soft", contradiction: "border-conflict bg-conflict-soft", suggested: "border-dashed border-faint bg-card", obsolete: "border-line bg-paper opacity-60",
};
const REACH_LABEL: Record<string, string> = { changed: "Changing", direct: "Directly affected", indirect: "Indirectly affected", new: "New" };
const REACH_STYLE: Record<string, string> = { changed: "ring-4 ring-conflict/60", direct: "ring-4 ring-unclear/60", indirect: "ring-4 ring-mark", new: "ring-4 ring-pending/50" };

const ANCHORS = [["left", "source", Position.Left], ["top", "source", Position.Top], ["bottom", "source", Position.Bottom], ["right", "target", Position.Right], ["top", "target", Position.Top], ["bottom", "target", Position.Bottom]] as const;

function Card({ data: { n }, selected, isConnectable }: NodeProps<CardNode>) {
  return (
    <div style={{ width: NODE_W, minHeight: NODE_H }} className={`rounded-[10px] border-[1.5px] px-3 py-2 text-left ${STATUS_STYLE[n.status]} ${n.reach ? REACH_STYLE[n.reach] : ""} ${selected ? "outline-2 outline-offset-2 outline-ink" : ""}`}>
      <Handle id="left" type="target" position={Position.Left} isConnectable={isConnectable} className={isConnectable ? "" : "!opacity-0"} />
      {/* Anchors only: they let a line leave from whichever side faces the other component. */}
      {ANCHORS.map(([id, type, position]) => <Handle key={id + type} id={id} type={type} position={position} isConnectable={false} className="!pointer-events-none !opacity-0" />)}
      <p className={`text-sm font-semibold leading-tight ${n.status === "obsolete" || n.obsolete ? "line-through" : ""}`}>{n.label}</p>
      <p className="mt-1 text-xs text-muted">{n.reach ? `${REACH_LABEL[n.reach]}${n.obsolete ? ", may be obsolete" : ""}` : NODE_LABEL[n.status]}</p>
      {n.review && <p className="mt-1 inline-block rounded bg-mark px-1.5 text-xs font-medium">Needs review</p>}
      <Handle id="right" type="source" position={Position.Right} isConnectable={isConnectable} className={isConnectable ? "" : "!opacity-0"} />
    </div>
  );
}
const Area = ({ data }: NodeProps<AreaNode>) => <div className="size-full rounded-2xl bg-ink/[0.035] px-4 py-3 text-sm font-semibold text-muted">{data.name}</div>;
const nodeTypes = { card: Card, area: Area };

/** Bring the selected component and its neighbours into view; show everything again when cleared. */
function Focus({ selected, edges }: { selected?: string | null; edges: MapEdge[] }) {
  const { fitView } = useReactFlow();
  const last = useRef<string | null | undefined>(null);
  useEffect(() => {
    if ((selected ?? null) === (last.current ?? null)) return;
    last.current = selected;
    const near = selected ? [selected, ...edges.flatMap((e) => (e.source === selected ? [e.target] : e.target === selected ? [e.source] : []))].map((id) => ({ id })) : undefined;
    // Wait for the side panel to open, which changes the width of the map.
    const t = setTimeout(() => fitView({ nodes: near, padding: near ? 0.15 : 0.08, maxZoom: 1, duration: 350 }), 80);
    return () => clearTimeout(t);
  }, [selected, edges, fitView]);
  return null;
}

export function ProjectMap({ nodes, edges, selected, onSelect, onMove, onConnect, height = "h-[min(44rem,72dvh)]" }: {
  nodes: MapNode[]; edges: MapEdge[]; selected?: string | null; onSelect?: (id: string | null) => void;
  onMove?: (positions: { id: string; x: number; y: number }[]) => void; onConnect?: (source: string, target: string) => void; height?: string;
}) {
  const editable = !!onMove;
  const [cards, setCards, onNodesChange] = useNodesState<CardNode | AreaNode>([]);
  useEffect(() => {
    setCards(nodes.map((n) => ({ id: n.id, type: "card" as const, position: { x: n.x, y: n.y }, data: { n }, selected: n.id === selected, ariaLabel: `${n.label}, ${NODE_LABEL[n.status]}` })));
  }, [nodes, selected, setCards]);

  // Areas follow their members while a component is being dragged.
  const all = useMemo(() => {
    const live = cards.filter((c): c is CardNode => c.type === "card");
    const areas: AreaNode[] = groupBoxes(live.map((c) => ({ ...c.data.n, ...c.position }))).map((b) => ({
      id: `area:${b.name}`, type: "area", position: { x: b.x, y: b.y }, width: b.width, height: b.height, measured: { width: b.width, height: b.height }, style: { pointerEvents: "none" }, data: { name: b.name },
      draggable: false, selectable: false, focusable: false, connectable: false, zIndex: -1,
    }));
    return [...areas, ...live];
  }, [cards]);

  const lines: Edge[] = useMemo(() => { const at = new Map(cards.map((c) => [c.id, c.position])); return edges.map((e) => {
    const s = at.get(e.source), t = at.get(e.target);
    const dx = s && t ? t.x - s.x : 1, dy = s && t ? t.y - s.y : 0;
    const [sourceHandle, targetHandle] = Math.abs(dx) < NODE_W
      // Neighbours in a column connect directly; anything further goes around the cards in between.
      ? (Math.abs(dy) > 150 ? ["right", "right"] : dy < 0 ? ["top", "bottom"] : ["bottom", "top"]) : dx > 0 ? ["right", "left"] : ["left", "right"];
    const near = selected && (e.source === selected || e.target === selected);
    const color = e.isNew ? "#2f5fd0" : near ? "#15181e" : "#a3abb8";
    return { id: e.id, source: e.source, target: e.target, sourceHandle, targetHandle, ...(sourceHandle === targetHandle && { type: "smoothstep", pathOptions: { offset: 16, borderRadius: 10 } }), animated: e.isNew, style: { stroke: color, strokeWidth: near || e.isNew ? 2.2 : 1.4, strokeDasharray: e.kind === "uses" ? "5 4" : undefined }, markerEnd: { type: MarkerType.ArrowClosed, color, width: 16, height: 16 }, zIndex: 0 };
  }); }, [edges, selected, cards]);

  return (
    <div className={`${height} overflow-hidden rounded-xl border border-line bg-card`} data-testid="project-map">
      <ReactFlow nodes={all} edges={lines} nodeTypes={nodeTypes} onNodesChange={onNodesChange} attributionPosition="bottom-left" fitView fitViewOptions={{ padding: 0.08, minZoom: 0.55 }} minZoom={0.2} maxZoom={1.6}
        nodesDraggable={editable} nodesConnectable={!!onConnect} edgesFocusable={false} deleteKeyCode={null}
        onNodeClick={(_, n) => n.type === "card" && onSelect?.(n.id)} onPaneClick={() => onSelect?.(null)}
        onNodeDragStop={(_, __, moved) => onMove?.(moved.filter((n) => n.type === "card").map((n) => ({ id: n.id, x: n.position.x, y: n.position.y })))}
        onConnect={(c: Connection) => onConnect?.(c.source, c.target)}>
        <Background gap={22} color="#dfe3e9" /><Controls showInteractive={false} position="bottom-right" /><Focus selected={selected} edges={edges} />
      </ReactFlow>
    </div>
  );
}
