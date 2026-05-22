import csv
import io
import json
from typing import Any, Dict, List, Optional
import httpx
import structlog
from phoenix.infrastructure.db.uow import UnitOfWork
from phoenix.infrastructure.embeddings import get_embedding_engine

logger = structlog.get_logger()


class DataIngestionService:
    def __init__(self) -> None:
        self.embedder = get_embedding_engine()

    def _chunk_text(self, text: str, chunk_size: int = 1000, overlap: int = 200) -> List[str]:
        chunks = []
        if len(text) <= chunk_size:
            return [text]

        start = 0
        while start < len(text):
            end = start + chunk_size
            chunks.append(text[start:end])
            start += chunk_size - overlap
        return chunks

    async def ingest_file(
        self,
        tenant_id: str,
        filename: str,
        content: bytes,
        doc_type: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> int:
        """
        Ingest a file (CSV, TXT, JSON, etc.) into the semantic memory of a tenant.
        Returns the number of ingested chunks.
        """
        metadata = metadata or {}
        chunks_to_ingest: List[Dict[str, Any]] = []

        if filename.endswith(".csv"):
            text_data = content.decode("utf-8", errors="ignore")
            reader = csv.DictReader(io.StringIO(text_data))
            row_count = 0
            for row in reader:
                # Format row semantically
                row_str = ", ".join(f"{k}: {v}" for k, v in row.items() if v)
                chunks_to_ingest.append({
                    "content": row_str,
                    "title": f"{filename} - Row {row_count + 1}",
                    "doc_type": "inventory" if "sku" in row_str.lower() or "stock" in row_str.lower() else doc_type,
                    "metadata": {**metadata, "row_index": row_count, **row}
                })
                row_count += 1
        elif filename.endswith(".json"):
            try:
                data = json.loads(content.decode("utf-8", errors="ignore"))
                if isinstance(data, list):
                    for idx, item in enumerate(data):
                        item_str = json.dumps(item, ensure_ascii=False)
                        chunks_to_ingest.append({
                            "content": item_str,
                            "title": f"{filename} - Item {idx + 1}",
                            "doc_type": doc_type,
                            "metadata": {**metadata, "item_index": idx, **(item if isinstance(item, dict) else {})}
                        })
                else:
                    item_str = json.dumps(data, ensure_ascii=False)
                    chunks_to_ingest.append({
                        "content": item_str,
                        "title": filename,
                        "doc_type": doc_type,
                        "metadata": metadata
                    })
            except Exception as e:
                logger.error("ingestion.json_parse_failed", error=str(e))
                raise ValueError("Invalid JSON file content")
        else:
            # Fallback to plain text chunking
            text_content = content.decode("utf-8", errors="ignore")
            chunks = self._chunk_text(text_content)
            for idx, chunk in enumerate(chunks):
                chunks_to_ingest.append({
                    "content": chunk,
                    "title": f"{filename} - Chunk {idx + 1}",
                    "doc_type": doc_type,
                    "metadata": {**metadata, "chunk_index": idx}
                })

        if not chunks_to_ingest:
            return 0

        # Generate embeddings in batch
        texts = [c["content"] for c in chunks_to_ingest]
        embeddings = await self.embedder.encode_batch(texts)

        async with UnitOfWork(tenant_id) as uow:
            for idx, chunk_data in enumerate(chunks_to_ingest):
                await uow.semantic_memory.add(
                    doc_type=chunk_data["doc_type"],
                    title=chunk_data["title"],
                    content=chunk_data["content"],
                    embedding=embeddings[idx],
                    metadata=chunk_data["metadata"]
                )
            await uow.commit()

        logger.info("ingestion.completed", tenant_id=tenant_id, filename=filename, chunks=len(chunks_to_ingest))
        return len(chunks_to_ingest)

    async def ingest_cloud_data(
        self,
        tenant_id: str,
        url: str,
        doc_type: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> int:
        """
        Download a file from a cloud URL and ingest it.
        """
        filename = url.split("/")[-1].split("?")[0] or "cloud_file"
        if not filename.endswith((".csv", ".json", ".txt", ".md")):
            filename += ".txt"

        async with httpx.AsyncClient() as client:
            resp = await client.get(url, timeout=30.0)
            resp.raise_for_status()
            content = resp.content

        return await self.ingest_file(
            tenant_id=tenant_id,
            filename=filename,
            content=content,
            doc_type=doc_type,
            metadata={**(metadata or {}), "cloud_source_url": url}
        )


_ingestion_service: DataIngestionService | None = None


def get_ingestion_service() -> DataIngestionService:
    global _ingestion_service
    if _ingestion_service is None:
        _ingestion_service = DataIngestionService()
    return _ingestion_service
