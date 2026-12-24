"""Unit tests for InferOps gateway endpoints and Prometheus metrics."""

from fastapi.testclient import TestClient
from main import _STATE, app

client = TestClient(app)


def test_health_and_ready():
    _STATE["ready"] = True
    assert client.get("/healthz").status_code == 200
    assert client.get("/readyz").status_code == 200


def test_home_ui():
    resp = client.get("/")
    assert resp.status_code == 200
    assert "InferOps" in resp.text


def test_drain_and_resume_ready():
    _STATE["ready"] = True
    assert client.post("/admin/drain").status_code == 200
    assert client.get("/readyz").status_code == 503
    assert client.post("/admin/ready").status_code == 200
    assert client.get("/readyz").status_code == 200


def test_chat_completions_and_metrics():
    payload = {
        "model": "tinysql",
        "messages": [{"role": "user", "content": "Top 5 sellers by revenue"}],
    }
    resp = client.post("/v1/chat/completions", json=payload)
    assert resp.status_code == 200
    body = resp.json()
    assert body["model"] == "tinysql"
    assert "SELECT" in body["choices"][0]["message"]["content"]

    metrics_resp = client.get("/metrics")
    assert metrics_resp.status_code == 200
    assert "inferops_request_duration_seconds_bucket" in metrics_resp.text
