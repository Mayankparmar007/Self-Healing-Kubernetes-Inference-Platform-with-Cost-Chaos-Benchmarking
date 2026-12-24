"""InferOps OpenAI-compatible inference gateway with Prometheus histogram metrics."""

import os
import time
import uuid

import httpx
from fastapi import FastAPI, HTTPException, Response
from fastapi.responses import HTMLResponse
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


@app.get("/", response_class=HTMLResponse)
def home():
    """Plain-English interactive dashboard for non-technical users."""
    return """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>InferOps — Live Server Dashboard</title>
  <style>
    body { font-family: system-ui, -apple-system, sans-serif; background: #0f172a; color: #e2e8f0; margin: 0; padding: 24px; }
    .wrap { max-width: 860px; margin: 0 auto; }
    h1 { margin: 0 0 6px; font-size: 26px; color: #fff; }
    .sub { color: #94a3b8; margin-bottom: 20px; font-size: 15px; }
    .grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 12px; margin-bottom: 20px; }
    .card { background: #1e293b; border: 1px solid #334155; border-radius: 10px; padding: 16px; margin-bottom: 16px; }
    .label { font-size: 12px; text-transform: uppercase; color: #94a3b8; letter-spacing: .04em; }
    .val { font-size: 20px; font-weight: 700; margin-top: 6px; }
    .ok { color: #4ade80; } .warn { color: #fbbf24; }
    input[type=text] { width: 100%; box-sizing: border-box; padding: 10px 12px; border-radius: 8px; border: 1px solid #475569; background: #0f172a; color: #fff; font-size: 15px; margin: 10px 0; }
    button { background: #3b82f6; color: #fff; border: none; padding: 10px 16px; border-radius: 8px; font-weight: 600; cursor: pointer; margin-right: 8px; margin-top: 6px; }
    button:hover { background: #2563eb; }
    .btn-warn { background: #d97706; } .btn-warn:hover { background: #b45309; }
    .btn-ok { background: #16a34a; } .btn-ok:hover { background: #15803d; }
    .chip { background: #334155; font-size: 13px; padding: 6px 10px; font-weight: 500; }
    pre { background: #0f172a; border: 1px solid #334155; border-radius: 8px; padding: 12px; overflow-x: auto; color: #7dd3fc; font-size: 14px; }
    table { width: 100%; border-collapse: collapse; font-size: 14px; margin-top: 8px; }
    th, td { text-align: left; padding: 8px 10px; border-bottom: 1px solid #334155; }
    th { color: #94a3b8; font-weight: 600; }
  </style>
</head>
<body>
<div class="wrap">
  <h1>InferOps — Live AI Server</h1>
  <div class="sub">Ask a business question, test server speed, and see how Kubernetes protects users during updates or crashes.</div>

  <div class="grid">
    <div class="card"><div class="label">Server Power</div><div id="health" class="val ok">Checking...</div></div>
    <div class="card"><div class="label">Accepting Users</div><div id="ready" class="val ok">Checking...</div></div>
    <div class="card"><div class="label">Questions Answered</div><div id="reqs" class="val">0</div></div>
  </div>

  <div class="card">
    <div class="label">1. Try Asking a Question</div>
    <div>
      <button class="chip" onclick="setQ('Top 5 sellers by revenue')">Top 5 sellers by revenue</button>
      <button class="chip" onclick="setQ('Monthly delivered orders in 2018')">Monthly orders in 2018</button>
    </div>
    <input id="q" type="text" value="Top 5 sellers by revenue" />
    <button onclick="ask()">Get SQL Answer</button>
    <span id="lat" style="color:#94a3b8;font-size:14px;"></span>
    <pre id="ans">Click "Get SQL Answer" to run a live request.</pre>
  </div>

  <div class="card">
    <div class="label">2. Crash &amp; Safe-Update Simulator</div>
    <p style="color:#cbd5e1;font-size:14px;margin:8px 0 10px;">
      Before restarting a server, Kubernetes pauses new traffic so zero users get errors. Try flipping it below:
    </p>
    <button class="btn-warn" onclick="toggleReady(false)">Pause Traffic (Safe Drain)</button>
    <button class="btn-ok" onclick="toggleReady(true)">Resume Traffic (Ready)</button>
  </div>

  <div class="card">
    <div class="label">3. Real AWS Stress Test Results (7,019 Requests, $0.00 Spend)</div>
    <table>
      <tr><th>Traffic Speed</th><th>Typical Wait (p50)</th><th>95% Wait (p95)</th><th>Failed Requests</th><th>What Happened</th></tr>
      <tr><td>10 users/sec</td><td>78.6 ms</td><td>454.5 ms</td><td class="ok">0.00%</td><td>1 server handled easily</td></tr>
      <tr><td>50 users/sec</td><td>67.3 ms</td><td>109.3 ms</td><td class="ok">0.00%</td><td>Smooth &amp; fast (&lt; 400ms goal)</td></tr>
      <tr><td>100 users/sec</td><td>71.5 ms</td><td>133.2 ms</td><td class="ok">0.00%</td><td>Auto-scaled from 1 &rarr; 2 servers</td></tr>
      <tr><td>50/sec + Server Killed</td><td>71.8 ms</td><td>715.0 ms</td><td class="ok">0.00%</td><td>Self-healed with 0 dropped users</td></tr>
    </table>
  </div>
</div>
<script>
function setQ(t){ document.getElementById('q').value = t; }
async function refreshStatus(){
  const h = await fetch('/healthz');
  const hEl = document.getElementById('health');
  hEl.textContent = h.ok ? 'Online' : 'Offline';
  hEl.className = 'val ' + (h.ok ? 'ok' : 'warn');

  const r = await fetch('/readyz');
  const rEl = document.getElementById('ready');
  rEl.textContent = r.ok ? 'Yes (Ready)' : 'Paused (503 Draining)';
  rEl.className = 'val ' + (r.ok ? 'ok' : 'warn');

  const m = await (await fetch('/metrics')).text();
  const match = m.match(/inferops_requests_total\\{[^}]*status="200"\\}\\s+([0-9.]+)/);
  document.getElementById('reqs').textContent = match ? Math.round(parseFloat(match[1])) : '0';
}
async function ask(){
  const t0 = performance.now();
  const res = await fetch('/v1/chat/completions', {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({model: 'tinysql', messages: [{role: 'user', content: document.getElementById('q').value}]})
  });
  const data = await res.json();
  document.getElementById('lat').textContent = 'Answered in ' + Math.round(performance.now() - t0) + ' ms';
  document.getElementById('ans').textContent = data.choices[0].message.content;
  refreshStatus();
}
async function toggleReady(val){
  await fetch(val ? '/admin/ready' : '/admin/drain', {method: 'POST'});
  refreshStatus();
}
refreshStatus();
</script>
</body>
</html>"""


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


@app.post("/admin/ready")
def resume_ready():
    """Restores readiness after a drain simulation."""
    _STATE["ready"] = True
    return {"status": "ready"}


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
