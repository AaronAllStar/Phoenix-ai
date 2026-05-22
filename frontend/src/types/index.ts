export type ExpertName =
  | "executive_assistant"
  | "logistics"
  | "data_analysis"
  | "risk_compliance"
  | "strategic_planning";

export type ActiveSection =
  | "cockpit"
  | "logistics"
  | "data"
  | "risk"
  | "strategy"
  | "builder";

export type RiskLevel = "low" | "medium" | "high" | "critical";
export type TrendDirection = "up" | "down" | "stable";
export type ShipmentStatus = "pending" | "in_transit" | "delivered" | "delayed";

export interface ExpertOutput {
  expert_name: string;
  content: string;
  structured_data: Record<string, unknown>;
  confidence: number;
  reasoning: string;
  tools_used: string[];
  latency_ms: number;
  token_count: number;
}

export interface RoutingTrace {
  expert_scores_raw: Record<string, number>;
  expert_scores_softmax: Record<string, number>;
  selected_experts: string[];
  reasoning: string;
}

export interface ExecutionStep {
  step_id: string;
  node_name: string;
  action: string;
  input_summary: string;
  output_summary: string;
  duration_ms: number;
  parallel_with: string[];
  timestamp: string;
}

export interface AgentChatResponse {
  request_id: string;
  response: string;
  experts_selected: string[];
  expert_scores: Record<string, number>;
  routing_reasoning: string;
  latency_ms: number;
  model: string;
  guardrails_applied: string[];
  aggregation: {
    strategy: string;
    weights: Record<string, number>;
    expert_contributions: Record<string, { weight: number; confidence: number }>;
  };
  execution_trace: ExecutionStep[];
  bus_conversation_graph: Record<string, unknown>;
}

export interface ChatMessage {
  role: "user" | "assistant";
  content: string;
  response?: AgentChatResponse;
  timestamp: number;
}

export interface InventoryItem {
  sku: string;
  name: string;
  stock: number;
  reorder_point: number;
  warehouse: string;
  category: string;
  last_updated: string;
}

export interface Shipment {
  id: string;
  origin: string;
  destination: string;
  status: ShipmentStatus;
  eta: string;
  carrier: string;
  tracking_url?: string;
}

export interface RiskIndicator {
  id: string;
  name: string;
  level: RiskLevel;
  score: number;
  trend: TrendDirection;
  description: string;
  last_updated: string;
}

export interface ComplianceCheck {
  name: string;
  status: "pass" | "fail" | "warning";
  lastCheck: string;
}

export interface ScenarioConfig {
  name: string;
  variables: Record<string, number>;
  description: string;
}

export interface ScenarioResult {
  name: string;
  roi: number;
  revenue: number;
  cost: number;
  risk: RiskLevel;
  recommendation: string;
  confidence: number;
}

export interface AgentNode {
  id: string;
  type: "expert" | "condition" | "action" | "trigger";
  expert?: ExpertName;
  label: string;
  config: Record<string, unknown>;
  position: { x: number; y: number };
}

export interface AgentEdge {
  id: string;
  source: string;
  target: string;
  label?: string;
  condition?: string;
}

export interface AgentFlow {
  id: string;
  name: string;
  nodes: AgentNode[];
  edges: AgentEdge[];
  tenant_id: string;
  created_at: string;
  updated_at: string;
}

export interface TenantConfig {
  tenant_id: string;
  name: string;
  routing_profile: Record<string, unknown>;
  guardrails: Record<string, unknown>;
}

export interface Meeting {
  time: string;
  title: string;
  attendees: number;
  priority: "high" | "medium" | "normal";
}

export interface Alert {
  type: string;
  message: string;
  severity: RiskLevel;
}

export interface KPI {
  label: string;
  value: string;
  target: string;
  status: "good" | "warning" | "bad";
}

export interface Anomaly {
  metric: string;
  value: string;
  expected: string;
  severity: RiskLevel;
}

export interface DashboardEvent {
  type: string;
  request_id?: string;
  tenant_id?: string;
  expert?: string;
  confidence?: number;
  latency_ms?: number;
  check?: string;
  passed?: boolean;
  reason?: string;
  selected_experts?: string[];
  scores?: Record<string, number>;
}
