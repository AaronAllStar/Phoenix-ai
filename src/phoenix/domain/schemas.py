from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional
from uuid import UUID, uuid4

from pydantic import BaseModel, Field


class MessageType(str, Enum):
    ROUTE_REQUEST = "route.request"
    ROUTE_DECISION = "route.decision"
    EXPERT_INVOCATION = "expert.invocation"
    EXPERT_OUTPUT = "expert.output"
    AGGREGATION_REQUEST = "aggregation.request"
    AGGREGATION_RESULT = "aggregation.result"
    LATERAL_QUERY = "lateral.query"
    LATERAL_RESPONSE = "lateral.response"
    GUARDRAIL_CHECK = "guardrail.check"
    GUARDRAIL_VERDICT = "guardrail.verdict"
    MEMORY_READ = "memory.read"
    MEMORY_WRITE = "memory.write"
    DASHBOARD_EVENT = "dashboard.event"


class Priority(str, Enum):
    CRITICAL = "critical"
    HIGH = "high"
    NORMAL = "normal"
    LOW = "low"


class ExpertName(str, Enum):
    EXECUTIVE_ASSISTANT = "executive_assistant"
    LOGISTICS = "logistics"
    DATA_ANALYSIS = "data_analysis"
    RISK_COMPLIANCE = "risk_compliance"
    STRATEGIC_PLANNING = "strategic_planning"


class AgentChatRequest(BaseModel):
    tenant_id: str = Field(..., min_length=1, max_length=100)
    session_id: Optional[str] = None
    message: str = Field(..., min_length=1, max_length=10000)
    context: Dict[str, Any] = Field(default_factory=dict)
    max_experts: int = Field(default=2, ge=1, le=5)
    temperature: Optional[float] = Field(default=None, ge=0.0, le=2.0)
    force_expert: Optional[str] = None


class ExpertOutput(BaseModel):
    expert_name: str
    content: str
    structured_data: Dict[str, Any] = Field(default_factory=dict)
    confidence: float = Field(ge=0.0, le=1.0)
    reasoning: str = ""
    tools_used: List[str] = Field(default_factory=list)
    latency_ms: float = 0.0
    token_count: int = 0
    metadata: Dict[str, Any] = Field(default_factory=dict)


class RoutingTrace(BaseModel):
    input_embedding_dim: int
    expert_scores_raw: Dict[str, float]
    expert_scores_softmax: Dict[str, float]
    selected_experts: List[str]
    selection_threshold: float
    k_requested: int
    k_selected: int
    override_applied: bool = False
    override_reason: Optional[str] = None
    reasoning: str


class ExecutionStep(BaseModel):
    step_id: str = Field(default_factory=lambda: str(uuid4()))
    node_name: str
    action: str
    input_summary: str
    output_summary: str
    duration_ms: float
    parallel_with: List[str] = Field(default_factory=list)
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class BusMessage(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid4()))
    type: MessageType
    source_expert: str
    target_expert: Optional[str] = None
    payload: Dict[str, Any] = Field(default_factory=dict)
    priority: Priority = Priority.NORMAL
    correlation_id: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    ttl_seconds: int = 30


class AggregationMetadata(BaseModel):
    strategy: str
    weights: Dict[str, float]
    expert_contributions: Dict[str, Dict[str, Any]]


class AgentChatResponse(BaseModel):
    request_id: str = Field(default_factory=lambda: str(uuid4()))
    response: str
    experts_selected: List[str]
    expert_scores: Dict[str, float]
    routing_reasoning: str
    latency_ms: float
    model: str
    guardrails_applied: List[str] = Field(default_factory=list)
    aggregation: AggregationMetadata
    execution_trace: List[ExecutionStep] = Field(default_factory=list)
    bus_conversation_graph: Dict[str, Any] = Field(default_factory=dict)


class MemoryEntry(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid4()))
    tenant_id: str
    session_id: str
    role: str
    content: str
    expert_used: Optional[str] = None
    embedding: Optional[List[float]] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=datetime.utcnow)


class TenantConfig(BaseModel):
    tenant_id: str
    routing_profile: Dict[str, Any] = Field(default_factory=lambda: {
        "default_k": 2,
        "expert_weights_override": {},
        "blocked_experts": [],
    })
    guardrails: Dict[str, Any] = Field(default_factory=lambda: {
        "policy_rules": {},
        "bias_strictness": "medium",
        "required_disclaimer": "",
    })
    memory: Dict[str, Any] = Field(default_factory=lambda: {
        "session_ttl_hours": 24,
        "max_episodic_entries": 10000,
    })
    llm_config: Dict[str, Any] = Field(default_factory=lambda: {
        "temperature": 0.7,
        "max_tokens": 2048,
    })


class GuardrailVerdict(BaseModel):
    passed: bool
    check_name: str
    reason: str
    severity: str = "warning"
