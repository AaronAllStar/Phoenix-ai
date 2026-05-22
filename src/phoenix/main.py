from __future__ import annotations

import structlog
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from phoenix.config import get_settings
from phoenix.dashboard.ws_handler import get_dashboard_manager
from phoenix.gateway.routes import router as agent_router
from phoenix.gateway.websocket import ws_router
from phoenix.infrastructure.db.session import dispose_engine
from phoenix.infrastructure.redis.client import close_redis
from phoenix.bus.message_bus import get_message_bus
from prometheus_client import make_asgi_app
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from opentelemetry.sdk.resources import SERVICE_NAME, Resource


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger = structlog.get_logger()
    settings = get_settings()
    logger.info("phoenix.starting", env=settings.env)
    get_dashboard_manager()
    
    # Start Message Bus if distributed
    bus = get_message_bus()
    if hasattr(bus, "start"):
        await bus.start()
        
    yield
    logger.info("phoenix.shutting_down")
    
    # Stop Message Bus if distributed
    if hasattr(bus, "stop"):
        await bus.stop()
        
    await dispose_engine()
    await close_redis()


def create_app() -> FastAPI:
    settings = get_settings()

    app = FastAPI(
        title="Phoenix AaaS",
        description=(
            "Agent-as-a-Service multi-agent platform with Mixture of Experts routing. "
            "Orchestrates specialized AI agents for executive assistance, logistics, "
            "data analysis, risk compliance, and strategic planning."
        ),
        version="0.1.0",
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(agent_router)
    app.include_router(ws_router)
    
    # --- Observability ---
    # Metrics
    metrics_app = make_asgi_app()
    app.mount("/metrics", metrics_app)

    # Tracing
    resource = Resource(attributes={
        SERVICE_NAME: "phoenix-api"
    })
    provider = TracerProvider(resource=resource)
    processor = BatchSpanProcessor(OTLPSpanExporter(endpoint=settings.otel_exporter_otlp_endpoint, insecure=True))
    provider.add_span_processor(processor)
    trace.set_tracer_provider(provider)

    FastAPIInstrumentor.instrument_app(app)
    # ---------------------

    @app.get("/", tags=["System"])
    async def root():
        return {
            "service": "Phoenix AaaS",
            "version": "0.1.0",
            "docs": "/docs",
            "health": "/v1/health",
        }

    return app


app = create_app()
