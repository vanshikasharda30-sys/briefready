export type Category = "confirmed" | "unclear" | "missing" | "contradiction";
export type Approval = "pending" | "approved" | "rejected";
export type NodeStatus = Category | "pending" | "suggested" | "obsolete";
export type Channel = "call" | "email" | "chat" | "meeting" | "other";

export interface User { id: string; name: string; email: string; is_demo: boolean; expires_at: string | null }
export interface AIStatus { live_available: boolean; model: string | null; provider: string | null }

export interface Counts {
  requirements: number; pending: number; approved: number; confirmed: number;
  unclear: number; missing: number; contradiction: number; open_risks: number;
}
export interface Project {
  id: string; name: string; client_name: string; project_type: string; is_sample: boolean; ai_consent: boolean;
  analysis_engine: string; analysis_notice: string; revision: number; map_generated_at: string | null;
  created_at: string; updated_at: string; counts: Counts;
  answers: number; simulations: number; draft_changes: number; applied_changes: number; versions: number;
}
export interface Activity { id: string; project_id: string; kind: string; message: string; created_at: string; project_name: string }
export interface Dashboard {
  total_projects: number; pending_approvals: number; confirmed_requirements: number; unresolved_risks: number;
  projects: Project[]; activity: Activity[];
}
export interface ClientMessage { id: string; kind: "original" | "follow_up"; body: string; injection_flags: string[]; created_at: string }
export interface Source {
  id: string; kind: "message" | "response"; document_id: string; quote: string; start: number; end: number;
  question: string; is_sample: boolean; superseded: boolean;
}
export interface Requirement {
  id: string; ref: string; title: string; description: string; category: Category; confidence: "high" | "medium" | "low";
  risk: string; question: string; approval_status: Approval; origin: string; capability: string | null; excluded: boolean;
  is_scope_change: boolean; note: string; sources: Source[]; approvable: boolean; blocked_reason: string | null; updated_at: string;
}
export interface ClientResponse {
  id: string; requirement_id: string | null; question: string; answer: string; channel: Channel; is_sample: boolean; created_at: string;
}
export interface Absorbed { added: string[]; updated: string[]; scope_changes: string[] }

export interface SimMessage { id: string; role: "developer" | "client"; body: string; label: string; topics: string[]; created_at: string }
export interface SimReport { addressed: string[]; missed: string[]; uncertainties: string[]; suggested_questions: string[]; clarification_message: string }
export interface SimSession { id: string; engine: string; notice: string; ended_at: string | null; created_at: string; messages: SimMessage[]; report: SimReport | null }

export interface GraphNode {
  id: string; key: string; label: string; group: string; description: string; status: NodeStatus; needs_review: boolean;
  review_reason: string; origin: string; requirement_id: string | null; x: number; y: number;
}
export interface GraphEdge { id: string; source_id: string; target_id: string; kind: "requires" | "uses"; origin: string; why: string }
export interface Graph { generated: boolean; nodes: GraphNode[]; edges: GraphEdge[] }

export type Reach = "changed" | "direct" | "indirect" | "new";
export interface Impact {
  id: string; node_id: string | null; key: string; label: string; group: string; reach: Reach; obsolete: boolean;
  depth: number; path: string[]; reason: string; accepted: boolean;
}
export interface ProposedRisk { title: string; severity: Severity; why: string; consequence: string; question: string }
export interface Change {
  id: string; requirement_id: string; requirement_ref: string; status: "draft" | "applied" | "rejected";
  old_title: string; old_text: string; new_title: string; new_text: string; is_what_if: boolean; is_stale: boolean;
  explanation: string; engine: string; notice: string; risk_changes: { new?: ProposedRisk[]; easing?: string[] };
  ai_suggestions: { source: string; target: string; why: string }[]; impacts: Impact[]; created_at: string; decided_at: string | null;
  preview_nodes: { key: string; label: string; group: string; status: NodeStatus; x: number; y: number; reach: Reach | null; obsolete: boolean }[];
  preview_edges: { source: string; target: string; kind: string; new: boolean }[];
}

export type Severity = "low" | "medium" | "high" | "critical";
export type RiskStatus = "open" | "tracking" | "resolved" | "dismissed";
export interface Risk {
  id: string; kind: string; title: string; severity: Severity; source_text: string; source_label: string; why: string;
  consequence: string; question: string; status: RiskStatus; resolution_note: string; cleared: boolean; engine: string;
  requirement_id: string | null; updated_at: string;
}
export interface Version { id: string; number: number; label: string; summary: string; created_at: string; proposal_id: string | null }
export interface DiffGroup {
  added: { key: string; name: string }[]; removed: { key: string; name: string }[];
  changed: { key: string; name: string; changes: { field: string; before: unknown; after: unknown }[] }[];
}
export interface Diff { requirements: DiffGroup; components: DiffGroup; dependencies: { added: string[]; removed: string[] } }
export interface ApprovalRecord { id: string; entity_type: string; entity_label: string; from_status: string; to_status: string; note: string; created_at: string }
