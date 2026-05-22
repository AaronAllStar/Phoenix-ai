from __future__ import annotations

import asyncio
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from phoenix.domain.schemas import (
    AgentChatRequest,
    AgentChatResponse,
    BusMessage,
    ExpertOutput,
    MessageType,
    RoutingTrace,
)
from phoenix.bus.message_bus import MessageBus


@pytest.fixture
def bus() -> MessageBus:
    return MessageBus(max_queue_size=10)


@pytest.mark.asyncio
async def test_bus_publish_subscribe(bus: MessageBus) -> None:
    sub = bus.subscribe("test.*")
    msg = BusMessage(
        type=MessageType.EXPERT_OUTPUT,
        source_expert="test_expert",
        payload={"content": "hello"},
        correlation_id="req_123",
    )
    await bus.publish(msg)
    received = await asyncio.wait_for(sub.queue.get(), timeout=1.0)
    assert received.source_expert == "test_expert"
    assert received.payload["content"] == "hello"


@pytest.mark.asyncio
async def test_bus_pattern_matching(bus: MessageBus) -> None:
    sub_expert = bus.subscribe("expert.logistics.*")
    sub_guardrail = bus.subscribe("guardrail.*")

    msg = BusMessage(
        type=MessageType.EXPERT_OUTPUT,
        source_expert="logistics",
        payload={},
        correlation_id="req_1",
    )
    await bus.publish(msg)

    assert sub_expert.queue.qsize() == 1
    assert sub_guardrail.queue.qsize() == 0


@pytest.mark.asyncio
async def test_bus_query_timeout(bus: MessageBus) -> None:
    result = await bus.query(
        source="expert_a",
        target="expert_b",
        payload={"query": "test"},
        correlation_id="req_2",
        timeout_seconds=0.1,
    )
    assert result is None


def test_agent_chat_request_validation() -> None:
    req = AgentChatRequest(
        tenant_id="acme",
        message="test message",
    )
    assert req.tenant_id == "acme"
    assert req.max_experts == 2
    assert req.session_id is None


def test_expert_output_validation() -> None:
    out = ExpertOutput(
        expert_name="test",
        content="response",
        confidence=0.85,
    )
    assert out.expert_name == "test"
    assert out.confidence == 0.85
    assert out.structured_data == {}
    assert out.tools_used == []


def test_routing_trace_validation() -> None:
    trace = RoutingTrace(
        input_embedding_dim=384,
        expert_scores_raw={"a": 0.8, "b": 0.6},
        expert_scores_softmax={"a": 0.55, "b": 0.45},
        selected_experts=["a"],
        selection_threshold=0.15,
        k_requested=1,
        k_selected=1,
        reasoning="Expert a selected",
    )
    assert trace.selected_experts == ["a"]
    assert trace.k_selected == 1
