"""InferOps OpenAI-compatible inference gateway with Prometheus histogram metrics."""

import os
import time
import uuid

import httpx
from fastapi import FastAPI, HTTPException, Response
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest
from pydantic import BaseModel

app = FastAPI(title="InferOps Gateway", version="0.1.0")

# Readiness state allows graceful drain during pod termination tests.
_STATE = {"ready": True}

REQUEST_COUNT = Counter(
    "inferops_requests_total",
    "Total inference requests handled",
    ["endpoint", "status"],
)
REQUEST_LATENCY = Histogram(
    "inferops_request_duration_seconds",
    "End-to-end request latency in seconds",
    ["endpoint"],
    buckets=(0.01, 0.025, 0.05, 0.1, 0.2, 0.4, 0.75, 1.5, 3.0, 5.0),
)


class ChatMessage(BaseModel):
    role: str
    content: str


class ChatCompletionRequest(BaseModel):
    model: str | None = None
    messages: list[ChatMessage]
    temperature: float = 0.0
    max_tokens: int = 256


@app.get("/healthz")
def healthz():
    """Liveness probe endpoint."""
    return {"status": "alive"}


@app.get("/readyz")
def readyz():
    """Readiness probe endpoint checked by ALB / Kubernetes."""
    if not _STATE["ready"]:
        raise HTTPException(status_code=503, detail="draining")
    return {"status": "ready"}


@app.post("/admin/drain")
def drain():
    """Simulates readiness failure / preStop drain for chaos testing."""
    _STATE["ready"] = False
    return {"status": "draining"}


@app.get("/metrics")
def metrics():
    """Prometheus scrape endpoint."""
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.post("/v1/chat/completions")
async def chat_completions(payload: ChatCompletionRequest):
    """OpenAI-compatible chat completions endpoint routing to vLLM or mock/upstream."""
    start = time.perf_counter()
    endpoint = "/v1/chat/completions"
    upstream_url = os.getenv("UPSTREAM_BASE_URL", "").strip()
    upstream_key = os.getenv("UPSTREAM_API_KEY", "").strip()
    served_name = os.getenv("SERVED_MODEL_NAME", "tinysql")

    # Upstream forwarding when a vLLM or OpenAI-compatible backend is configured.
    if upstream_url and upstream_key:
        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                resp = await client.post(
                    f"{upstream_url.rstrip('/')}/chat/completions",
                    headers={"Authorization": f"Bearer {upstream_key}"},
                    json={
                        "model": os.getenv("UPSTREAM_MODEL", payload.model or served_name),
                        "messages": [m.model_dump() for m in payload.messages],
                        "temperature": payload.temperature,
                        "max_tokens": payload.max_tokens,
                    },
                )
            resp.raise_for_status()
            REQUEST_COUNT.labels(endpoint=endpoint, status="200").inc()
            return resp.json()
        except httpx.HTTPError as exc:
            REQUEST_COUNT.labels(endpoint=endpoint, status="502").inc()
            raise HTTPException(status_code=502, detail=f"Upstream error: {exc}") from exc
        finally:
            REQUEST_LATENCY.labels(endpoint=endpoint).observe(time.perf_counter() - start)

    # Deterministic lightweight fallback for CPU load tests without external API cost.
    try:
        user_prompt = next((m.content for m in reversed(payload.messages) if m.role == "user"), "")
        sql_preview = (
            "SELECT seller_id, SUM(price) AS revenue "
            "FROM order_items GROUP BY seller_id ORDER BY revenue DESC LIMIT 5;"
        )
        result = {
            "id": f"chatcmpl-{uuid.uuid4().hex[:12]}",
            "object": "chat.completion",
            "created": int(time.time()),
            "model": payload.model or served_name,
            "choices": [
                {
                    "index": 0,
                    "message": {"role": "assistant", "content": sql_preview},
                    "finish_reason": "stop",
                }
            ],
            "usage": {
                "prompt_tokens": max(1, len(user_prompt.split())),
                "completion_tokens": 18,
                "total_tokens": max(1, len(user_prompt.split())) + 18,
            },
        }
        REQUEST_COUNT.labels(endpoint=endpoint, status="200").inc()
        return result
    finally:
        REQUEST_LATENCY.labels(endpoint=endpoint).observe(time.perf_counter() - start)
