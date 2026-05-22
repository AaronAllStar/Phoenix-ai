import io
import pytest
import asyncio
from httpx import AsyncClient, ASGITransport
from phoenix.main import create_app
from phoenix.gateway.auth import create_jwt_token
from phoenix.infrastructure.db.uow import UnitOfWork
from phoenix.infrastructure.redis.client import get_redis_client

@pytest.mark.asyncio
async def test_ingestion_and_evaluation_flow():
    app = create_app()
    tenant_id = "demo-acme"
    token = create_jwt_token(tenant_id)
    headers = {"Authorization": f"Bearer {token}"}
    
    # 1. Ingestion: Upload a CSV with inventory data (e.g. SKU and stocks)
    csv_content = "sku,description,stock,price\nSKU-4215,Microchip Premium A,150,45.0\nSKU-9999,Super Sensor B,0,12.5\n"
    
    async with AsyncClient(transport=ASGITransport(app), base_url="http://test") as client:
        # Ingest file
        files = {
            "file": ("inventory.csv", io.BytesIO(csv_content.encode("utf-8")), "text/csv")
        }
        data = {
            "doc_type": "inventory",
            "metadata_json": '{"source": "test"}'
        }
        
        response = await client.post(
            "/v1/memory/ingest/file",
            files=files,
            data=data,
            headers=headers
        )
        assert response.status_code == 200
        res_data = response.json()
        assert res_data["status"] == "success"
        assert res_data["chunks_ingested"] >= 1
        
        # Verify pgvector content in semantic memory
        async with UnitOfWork(tenant_id) as uow:
            from phoenix.infrastructure.embeddings import get_embedding_engine
            embedder = get_embedding_engine()
            query_emb = await embedder.encode_single("SKU-4215")
            memories = await uow.semantic_memory.search_similar(query_emb, limit=5)
            assert len(memories) >= 1
            # Check if one of them contains SKU-4215
            found = False
            for mem in memories:
                if "SKU-4215" in mem["content"]:
                    found = True
                    break
            assert found, "Uploaded CSV row SKU-4215 not found in semantic memory!"

        # 2. Query Agent via /v1/agents/chat with SKU-4215
        chat_req = {
            "tenant_id": tenant_id,
            "message": "Cuál es el stock actual del microchip SKU-4215?",
            "max_experts": 2
        }
        
        # Flush redis evaluation metrics first to ensure clean test
        redis_client = get_redis_client()
        await redis_client.delete(
            "metrics:evaluation:relevance",
            "metrics:evaluation:groundedness",
            "metrics:evaluation:actionability",
            "metrics:evaluation:count"
        )
        
        chat_response = await client.post(
            "/v1/agents/chat",
            json=chat_req,
            headers=headers
        )
        assert chat_response.status_code == 200
        chat_res_data = chat_response.json()
        assert "response" in chat_res_data
        
        # Since evaluation is triggered asynchronously, wait up to 3 seconds for it to complete
        eval_completed = False
        for _ in range(30):
            count_val = await redis_client.hget("metrics:evaluation:count", "total")
            if count_val and int(count_val) > 0:
                eval_completed = True
                break
            await asyncio.sleep(0.1)
            
        assert eval_completed, "Asynchronous LLM evaluation did not complete within timeout!"
        
        # 3. Assert Redis metrics
        count = int(await redis_client.hget("metrics:evaluation:count", "total"))
        relevance = float(await redis_client.hget("metrics:evaluation:relevance", "total"))
        groundedness = float(await redis_client.hget("metrics:evaluation:groundedness", "total_groundedness"))
        actionability = float(await redis_client.hget("metrics:evaluation:actionability", "total_actionability"))
        
        assert count == 1
        assert relevance > 0.0
        assert groundedness > 0.0
        assert actionability > 0.0
        
        # 4. Check API route GET /v1/evaluation/summary
        summary_response = await client.get(
            "/v1/evaluation/summary",
            headers=headers
        )
        assert summary_response.status_code == 200
        summary_data = summary_response.json()
        assert summary_data["total_evaluations"] == 1
        assert summary_data["average_relevance"] == round(relevance, 2)
        assert summary_data["average_groundedness"] == round(groundedness, 2)
        assert summary_data["average_actionability"] == round(actionability, 2)
        
        # 5. Assert evaluation was stored in PostgreSQL agent_evaluation table
        async with UnitOfWork(tenant_id) as uow:
            # Retrieve last evaluations
            evaluations = await uow.evaluation.get_all(limit=5)
            assert len(evaluations) >= 1
            last_eval = evaluations[0]
            # Since the model returns the mocked values from MockLLMEngine for relevance/groundedness/actionability:
            assert last_eval.relevance_score == 0.95
            assert last_eval.groundedness_score == 0.88
            assert last_eval.actionability_score == 0.90
            assert "highly relevant" in last_eval.reasoning.lower() or "altamente relevante" in last_eval.reasoning.lower()
            
            # Check audit log as well
            audit_events = await uow.audit_log.get_by_tenant(tenant_id=tenant_id, limit=10)
            eval_audit_exists = any(e.event_type == "evaluation" for e in audit_events)
            assert eval_audit_exists, "Evaluation audit event not found in audit logs!"
