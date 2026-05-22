from __future__ import annotations

import abc
from typing import Any, Dict, Optional

import httpx
import structlog

logger = structlog.get_logger()


class EnterpriseAdapter(abc.ABC):
    @abc.abstractmethod
    async def query(self, endpoint: str, params: Dict[str, Any]) -> Dict[str, Any]: ...

    @abc.abstractmethod
    async def health_check(self) -> bool: ...


class MockAdapter(EnterpriseAdapter):
    def __init__(self, name: str) -> None:
        self.name = name

    async def query(self, endpoint: str, params: Dict[str, Any]) -> Dict[str, Any]:
        logger.info("adapter.mock_query", adapter=self.name, endpoint=endpoint)
        return {"status": "mock", "adapter": self.name, "endpoint": endpoint, "data": {}}

    async def health_check(self) -> bool:
        return True


class HTTPAdapter(EnterpriseAdapter):
    def __init__(self, name: str, base_url: str, api_key: Optional[str] = None) -> None:
        self.name = name
        self.base_url = base_url
        self.api_key = api_key
        self._client: Optional[httpx.AsyncClient] = None

    async def _get_client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            headers = {}
            if self.api_key:
                headers["Authorization"] = f"Bearer {self.api_key}"
            self._client = httpx.AsyncClient(
                base_url=self.base_url, headers=headers, timeout=30.0
            )
        return self._client

    async def query(self, endpoint: str, params: Dict[str, Any]) -> Dict[str, Any]:
        try:
            client = await self._get_client()
            response = await client.get(endpoint, params=params)
            response.raise_for_status()
            return response.json()
        except Exception as e:
            logger.error("adapter.query_failed", adapter=self.name, error=str(e))
            return {"error": str(e), "adapter": self.name}

    async def health_check(self) -> bool:
        try:
            client = await self._get_client()
            response = await client.get("/health")
            return response.status_code == 200
        except Exception:
            return False

    async def close(self) -> None:
        if self._client and not self._client.is_closed:
            await self._client.aclose()


class AdapterRegistry:
    def __init__(self) -> None:
        self._adapters: Dict[str, EnterpriseAdapter] = {}

    def register(self, name: str, adapter: EnterpriseAdapter) -> None:
        self._adapters[name] = adapter

    def get(self, name: str) -> Optional[EnterpriseAdapter]:
        return self._adapters.get(name)

    def list_adapters(self) -> list[str]:
        return list(self._adapters.keys())

    async def health_all(self) -> Dict[str, bool]:
        results = {}
        for name, adapter in self._adapters.items():
            results[name] = await adapter.health_check()
        return results


_registry = AdapterRegistry()


def get_adapter_registry() -> AdapterRegistry:
    return _registry
