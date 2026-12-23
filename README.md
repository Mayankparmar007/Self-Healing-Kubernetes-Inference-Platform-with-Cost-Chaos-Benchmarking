# InferOps — Self-Healing Kubernetes Inference Platform

Production-shaped AWS inference platform built to deploy, autoscale, monitor, and load-test **TinySQL** (`Mayank-0Par/tinysql-3b-olist`) with cost and chaos benchmarking.

## Architecture

- **Inference Gateway (`app/`):** FastAPI OpenAI-compatible server exposing `/v1/chat/completions`, `/healthz`, `/readyz` (with graceful drain support), and `/metrics` (Prometheus latency histograms).
- **Infrastructure as Code (`infra/terraform/`):**
  - `bootstrap/`: S3 remote state, DynamoDB locking, GitHub Actions OIDC IAM role (zero static AWS keys), and a $20 AWS Budgets cap.
  - `modules/vpc`, `modules/ecr`, `modules/k3s-spot` (Tier A low-cost demo), `modules/eks` (Tier B load-test weekend).
- **Kubernetes & Observability (`deploy/helm/inferops/`, `monitoring/`):** Helm chart with rolling updates, `preStop` endpoint draining, HPA (1–5 replicas), `ServiceMonitor`, and PromQL histogram queries (`p50`/`p95`/`p99`).
- **CI/CD (`.github/workflows/deploy.yml`):** Ruff lint + pytest unit checks -> Docker build -> OIDC ECR push -> Helm upgrade.
- **Load & Chaos Testing (`loadtest/k6_ramp.js`):** Stepped ramp (`1 -> 10 -> 50 -> 100 RPS`) and 50 RPS chaos pod-kill verification.

## Quickstart (Local Gateway + Tests)

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --no-cache-dir -r app\requirements.txt
.\.venv\Scripts\python.exe -m pytest app\tests -v
.\.venv\Scripts\uvicorn.exe main:app --app-dir app --host 0.0.0.0 --port 8000
```

## Next Cloud Steps (Weeks 4–7)

1. Install local cloud CLIs (`terraform`, `aws`, `kubectl`, `helm`, `k6`).
2. Configure `aws configure` and run `infra/terraform/bootstrap` to create the S3 state bucket, OIDC role, and $20 billing budget.
3. Provision Tier A (`infra/terraform/environments/dev-k3s`), deploy with Helm (`-f deploy/helm/inferops/values-free-tier.yaml` for Free Tier NodePort `30080`), and run `loadtest/k6_ramp.js` to populate `INFRA_REPORT.md`.
