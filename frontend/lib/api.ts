export type ActorRole = "citizen" | "analyst" | "responder" | "clinician_reviewer";

export interface ActorIdentity {
  actorId: string;
  actorRole: ActorRole;
}

export interface BackendHealth {
  status: string;
  app_name: string;
  environment: string;
  database_connected: boolean;
  gemini_configured: boolean;
  gemini_primary_model: string;
  registered_domains: string[];
}

export interface OverviewData {
  auth_mode: string;
  total_incidents: number;
  open_incidents: number;
  conflicted_claims: number;
  unresolved_gaps: number;
  pending_approvals: number;
  audit_chain_valid: boolean;
  external_integrations_status: Record<string, string>;
}

export interface Incident {
  id: string;
  domain_id: string;
  title: string;
  description: string | null;
  status: string;
  is_synthetic_demo: boolean;
  created_at: string;
  updated_at: string;
}

export interface EvidenceAsset {
  id: string;
  incident_id: string;
  original_filename: string;
  sha256: string;
  declared_mime_type: string;
  detected_mime_type: string;
  byte_size: number;
  captured_at: string | null;
  uploaded_at: string;
  integrity_status: string;
  scan_status: string;
  processing_status: string;
  extracted_text_cache: Record<string, unknown> | null;
}

export interface ClaimSource {
  id: string;
  claim_id: string;
  asset_id: string;
  source_location: Record<string, unknown>;
  excerpt: string | null;
  provenance_validation_status: string;
}

export interface Claim {
  id: string;
  incident_id: string;
  subject: string;
  predicate: string;
  value: unknown;
  claim_type: string;
  claim_nature: string;
  provenance_status: string;
  verification_status: string;
  model_confidence: number | null;
  extraction_model: string;
  extraction_model_version: string;
  prompt_version: string;
  extracted_at: string;
  event_time: string | null;
  sources: ClaimSource[];
}

export interface VerificationItem {
  id: string;
  incident_id: string;
  rule_id: string;
  rule_version: string;
  status: string;
  explanation: string;
  affected_claim_ids: string[];
  evaluated_at: string;
}

export interface InformationGap {
  id: string;
  incident_id: string;
  field_key: string;
  subject: string;
  predicate: string;
  severity: string;
  prompt_question: string;
  resolved: boolean;
  resolved_by_claim_id: string | null;
  created_at: string;
}

export interface EvidenceRelation {
  id: string;
  incident_id: string;
  from_claim_id: string;
  to_claim_id: string;
  relation_type: string;
  origin: string;
}

export interface VerificationBundle {
  incident_id: string;
  gate_status: string;
  blocking_reasons: string[];
  verifications: VerificationItem[];
  gaps: InformationGap[];
  relations: EvidenceRelation[];
}

export interface TimelineEvent {
  id: string;
  incident_id: string;
  event_type: string;
  title: string;
  detail: string | null;
  event_time: string | null;
  observed_at: string | null;
  recorded_at: string;
  source_claim_id: string | null;
}

export interface GraphNode {
  id: string;
  node_type: "evidence_asset" | "claim" | "verification" | "action_proposal";
  label: string;
  status: string;
  metadata: Record<string, unknown>;
}

export interface GraphEdge {
  id: string;
  source: string;
  target: string;
  relation: string;
}

export interface EvidenceGraph {
  incident_id: string;
  nodes: GraphNode[];
  edges: GraphEdge[];
}

export interface ActionApproval {
  id: string;
  action_id: string;
  actor_id: string;
  actor_role: string;
  decision: string;
  rationale: string;
  decided_at: string;
}

export interface ActionProposal {
  id: string;
  incident_id: string;
  adapter_type: string;
  action_type: string;
  title: string;
  gate_status: string;
  payload: Record<string, unknown>;
  blocking_reasons: string[];
  required_roles: string[];
  created_at: string;
  approvals: ActionApproval[];
}

export interface SimulationAssumptionInput {
  assumption_id: string;
  assumption_type: "add_claim" | "resolve_conflict" | "override_claim" | "assume_gap_filled";
  subject: string;
  predicate: string;
  value: unknown;
  target_claim_id?: string | null;
  rationale: string;
}

export interface SimulationRecord {
  id: string;
  incident_id: string;
  actor_id: string;
  verified_facts: Array<Record<string, unknown>>;
  hypothetical_assumptions: Array<Record<string, unknown>>;
  rule_derived_results: Array<Record<string, unknown>>;
  action_eligibility_delta: {
    before_gate_status: string;
    after_gate_status: string;
    gate_changed: boolean;
    before_blocking_reasons: string[];
    after_blocking_reasons: string[];
    resolved_blockers: string[];
    new_blockers: string[];
    unresolved_gaps_before: number;
    unresolved_gaps_after: number;
  };
  created_at: string;
}

export interface AuditEventRecord {
  id: string;
  incident_id: string | null;
  prev_event_hash: string;
  event_type: string;
  actor_id: string;
  redacted_payload: Record<string, unknown>;
  schema_version: string;
  created_at: string;
  event_hash: string;
}

export interface AuditHistory {
  incident_id: string;
  chain_valid: boolean;
  checked_count: number;
  broken_event_id: string | null;
  reason: string | null;
  events: AuditEventRecord[];
}

export interface QRTokenIssue {
  jti: string;
  action_id: string;
  issued_to_role: string;
  expires_at: string;
  token: string;
  scope: string;
}

export interface QRTokenRedeem {
  jti: string;
  action_id: string;
  redeemed_by: string;
  redeemed_at: string;
  action: ActionProposal;
}

export function getApiBaseUrl(): string {
  const raw = (process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8000/api/v1").trim();
  if (raw.startsWith("http://") || raw.startsWith("https://")) {
    return raw.replace(/\/+$/, "");
  }
  const host = raw.replace(/\/+$/, "");
  const normalizedHost =
    !host.includes(".") && !host.startsWith("localhost") ? `${host}.onrender.com` : host;
  return `https://${normalizedHost}/api/v1`;
}

export async function fetchBackendHealth(): Promise<{
  reachable: boolean;
  data: BackendHealth | null;
  error: string | null;
}> {
  const baseUrl = getApiBaseUrl();
  try {
    const res = await fetch(`${baseUrl}/health`, { cache: "no-store" });
    if (!res.ok) {
      return { reachable: false, data: null, error: `HTTP ${res.status}` };
    }
    const data = (await res.json()) as BackendHealth;
    return { reachable: true, data, error: null };
  } catch (err) {
    return {
      reachable: false,
      data: null,
      error: err instanceof Error ? err.message : "Network error",
    };
  }
}

export async function apiRequest<T>(
  path: string,
  options: RequestInit = {},
  actor?: ActorIdentity
): Promise<T> {
  const baseUrl = getApiBaseUrl();
  const headers = new Headers(options.headers || {});
  if (actor) {
    headers.set("X-Actor-Id", actor.actorId);
    headers.set("X-Actor-Role", actor.actorRole);
  }
  if (!(options.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  const res = await fetch(`${baseUrl}${path}`, {
    ...options,
    headers,
    cache: "no-store",
  });
  if (!res.ok) {
    let detail = `HTTP ${res.status}`;
    try {
      const errBody = (await res.json()) as { detail?: string };
      if (errBody.detail) detail = errBody.detail;
    } catch {
      // ignore non-json error body
    }
    throw new Error(detail);
  }
  return (await res.json()) as T;
}
