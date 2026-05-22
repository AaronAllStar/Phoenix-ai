#!/usr/bin/env python3
"""
Phoenix AaaS — Integration Test: Logistics Flow
Tests the complete flow: signal → router → experts → aggregator

Usage:
    python scripts/test_logistics_flow.py
    
Requires: phoenix-api running on localhost:8000
"""
from __future__ import annotations

import json
import sys
import time

import httpx

BASE_URL = "http://localhost:8000"
TOKEN_CACHE_FILE = "/tmp/phoenix_test_token"


def get_test_token() -> str:
    try:
        import jwt
        return jwt.encode(
            {"tenant_id": "demo-logistics", "roles": ["user"], "iat": int(time.time())},
            "dev-secret-change-me",
            algorithm="HS256",
        )
    except ImportError:
        print("[WARN] PyJWT not installed, using pre-generated token")
        return "test-token"


def wait_for_service(timeout: int = 60) -> bool:
    print(f"Waiting for Phoenix API at {BASE_URL}...")
    start = time.time()
    while time.time() - start < timeout:
        try:
            r = httpx.get(f"{BASE_URL}/v1/health", timeout=5)
            if r.status_code == 200:
                print("  Service is healthy!")
                return True
        except (httpx.ConnectError, httpx.ReadTimeout):
            pass
        time.sleep(2)
    print("  TIMEOUT: Service not ready")
    return False


def test_health() -> bool:
    print("\n[TEST] Health check...")
    r = httpx.get(f"{BASE_URL}/v1/health")
    assert r.status_code == 200, f"Expected 200, got {r.status_code}"
    data = r.json()
    assert data["status"] == "healthy"
    print("  PASS")
    return True


def test_list_agents(token: str) -> bool:
    print("\n[TEST] List agents...")
    headers = {"Authorization": f"Bearer {token}"}
    r = httpx.get(f"{BASE_URL}/v1/agents", headers=headers)
    assert r.status_code == 200, f"Expected 200, got {r.status_code}"
    data = r.json()
    experts = data.get("experts", {})
    print(f"  Found {len(experts)} experts: {list(experts.keys())}")
    assert "logistics" in experts
    assert "data_analysis" in experts
    assert "risk_compliance" in experts
    print("  PASS")
    return True


def test_logistics_signal(token: str) -> bool:
    """
    Core integration test: Send a logistics signal that should activate
    both the Logistics Expert and Data Analysis Expert.
    """
    print("\n[TEST] Logistics signal → multi-expert routing...")
    headers = {"Authorization": f"Bearer {token}"}

    payload = {
        "tenant_id": "demo-logistics",
        "message": (
            "Necesito optimizar el inventario del almacén central. "
            "Los niveles de stock del producto SKU-4215 están por debajo del punto de reorden "
            "y las proyecciones de demanda para Q3 muestran un incremento del 35%. "
            "¿Qué acciones debo tomar y cuál es el impacto financiero estimado?"
        ),
        "max_experts": 3,
    }

    print(f"  Sending signal: '{payload['message'][:80]}...'")
    start = time.time()
    r = httpx.post(
        f"{BASE_URL}/v1/agents/chat",
        json=payload,
        headers=headers,
        timeout=120,
    )
    latency = time.time() - start

    assert r.status_code == 200, f"Expected 200, got {r.status_code}: {r.text}"
    data = r.json()

    print(f"  Latency: {latency:.2f}s")
    print(f"  Experts selected: {data.get('experts_selected', [])}")
    print(f"  Expert scores: {data.get('expert_scores', {})}")
    print(f"  Routing reasoning: {data.get('routing_reasoning', '')[:120]}...")
    print(f"  Response length: {len(data.get('response', ''))} chars")
    print(f"  Execution trace: {len(data.get('execution_trace', []))} steps")

    assert data.get("experts_selected"), "No experts selected"
    assert data.get("response"), "Empty response"
    assert data.get("latency_ms", 0) > 0

    experts = data["experts_selected"]
    assert "logistics" in experts, f"Logistics expert not selected: {experts}"

    bus_graph = data.get("bus_conversation_graph", {})
    if bus_graph:
        print(f"  Bus conversation: {list(bus_graph.keys())}")

    print("  PASS")
    return True


def test_risk_signal(token: str) -> bool:
    print("\n[TEST] Risk signal → risk_compliance expert...")
    headers = {"Authorization": f"Bearer {token}"}

    payload = {
        "tenant_id": "demo-logistics",
        "message": (
            "Evalúa el riesgo de fraude en la transacción TX-98234. "
            "El monto es $450,000 USD a una cuenta nueva en un país de alto riesgo. "
            "Sin historial de transacciones previas."
        ),
        "max_experts": 2,
    }

    r = httpx.post(
        f"{BASE_URL}/v1/agents/chat",
        json=payload,
        headers=headers,
        timeout=60,
    )

    assert r.status_code == 200, f"Expected 200, got {r.status_code}"
    data = r.json()

    print(f"  Experts: {data.get('experts_selected', [])}")
    assert "risk_compliance" in data.get("experts_selected", []), "Risk expert not selected"

    response = data.get("response", "")
    assert len(response) > 50, "Response too short"
    print(f"  Response preview: {response[:120]}...")
    print("  PASS")
    return True


def test_memory_recall(token: str) -> bool:
    print("\n[TEST] Memory recall...")
    headers = {"Authorization": f"Bearer {token}"}

    r = httpx.post(
        f"{BASE_URL}/v1/memory/recall",
        params={"query": "inventario stock reorden", "limit": 3},
        headers=headers,
    )

    assert r.status_code == 200, f"Expected 200, got {r.status_code}"
    data = r.json()
    print(f"  Recalled {data.get('total', 0)} memories")
    print("  PASS")
    return True


def test_system_stats(token: str) -> bool:
    print("\n[TEST] System stats...")
    headers = {"Authorization": f"Bearer {token}"}

    r = httpx.get(f"{BASE_URL}/v1/system/stats", headers=headers)
    assert r.status_code == 200
    data = r.json()
    print(f"  Dashboard connections: {data.get('dashboard_connections', 0)}")
    print("  PASS")
    return True


def main() -> int:
    print("=" * 60)
    print("Phoenix AaaS — Integration Test Suite")
    print("=" * 60)

    if not wait_for_service():
        return 1

    token = get_test_token()
    tests = [
        test_health,
        lambda: test_list_agents(token),
        lambda: test_logistics_signal(token),
        lambda: test_risk_signal(token),
        lambda: test_memory_recall(token),
        lambda: test_system_stats(token),
    ]

    passed = 0
    failed = 0
    for test in tests:
        try:
            if test():
                passed += 1
            else:
                failed += 1
        except Exception as e:
            print(f"  FAIL: {e}")
            failed += 1

    print("\n" + "=" * 60)
    print(f"Results: {passed} passed, {failed} failed")
    print("=" * 60)

    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
