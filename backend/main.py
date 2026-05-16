"""FastAPI application entry point — routers, CORS, rate limiting, WebSocket."""

import asyncio
from contextlib import asynccontextmanager
from datetime import datetime, timezone

from fastapi import FastAPI, Query, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware

from api.limiter import limiter
from api.routes import agents, auth, chat, drift, fairness, forecasts, kpis, models, overrides, review_queue
from core.logging import get_logger
from core.websocket import manager, redis_listener

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Start Redis pub/sub listener on startup; cancel it on shutdown."""
    listener_task = asyncio.create_task(redis_listener())
    yield
    listener_task.cancel()
    try:
        await listener_task
    except asyncio.CancelledError:
        pass


app = FastAPI(
    title="Demand-IQ API",
    description="Autonomous demand forecasting and self-improving ML system",
    version="0.1.0",
    lifespan=lifespan,
)

# ── Rate limiting ─────────────────────────────────────────────────────────────
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
app.add_middleware(SlowAPIMiddleware)

# ── CORS ──────────────────────────────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Routers ───────────────────────────────────────────────────────────────────
app.include_router(auth.router)
app.include_router(chat.router)
app.include_router(forecasts.router)
app.include_router(drift.router)
app.include_router(agents.router)
app.include_router(models.router)
app.include_router(review_queue.router)
app.include_router(overrides.router)
app.include_router(kpis.router)
app.include_router(fairness.router)


# ── Health ────────────────────────────────────────────────────────────────────

@app.get("/health")
async def health() -> dict:
    """Liveness probe — returns 200 with current timestamp."""
    return {"status": "ok", "ts": datetime.now(timezone.utc).isoformat()}


# ── WebSocket ─────────────────────────────────────────────────────────────────

@app.websocket("/ws/agent-events")
async def agent_events(
    websocket: WebSocket,
    token: str = Query(..., description="JWT Bearer token for authentication"),
) -> None:
    """Stream real-time agent decision events to the connected client.

    Connect with:
        ws://localhost:8000/ws/agent-events?token=<jwt>

    Events are published by agent nodes via Redis and forwarded to all connected
    clients. Schema: {event_type, timestamp, severity, message, payload}.
    The server does not expect inbound messages; the connection is one-directional.
    """
    from api.deps import get_ws_user
    from core.exceptions import CredentialsException

    try:
        await get_ws_user(token)
    except CredentialsException:
        await websocket.close(code=1008)  # 1008 = Policy Violation (auth failure)
        return

    await manager.connect(websocket)
    try:
        while True:
            # Block here to keep the connection alive.
            # Actual events arrive via Redis → manager.broadcast() from redis_listener().
            await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(websocket)
