# InferOps Infrastructure & Cost Report

> **Status:** Template ready — populate every cell after executing the live AWS load test (`loadtest/k6_ramp.js`) and Cost Explorer audit.

## 1. Latency, Reliability & Cost Benchmark

| Load Stage | p50 (ms) | p95 (ms) | p99 (ms) | Error Rate | Replicas | Cost / 1k req |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **10 RPS** | _pending_ | _pending_ | _pending_ | _pending_ | _pending_ | _pending_ |
| **50 RPS** | _pending_ | _pending_ | _pending_ | _pending_ | _pending_ | _pending_ |
| **100 RPS** | _pending_ | _pending_ | _pending_ | _pending_ | _pending_ | _pending_ |
| **50 RPS + Pod Kill (Chaos)** | _pending_ | _pending_ | _pending_ | _pending_ | _pending_ | _pending_ |

* **SLO Target:** `p95 < 400 ms` and `error rate < 0.5%` at 50 RPS.
* **Scale-out time (1 -> 5 replicas):** `_pending_ seconds`
* **Cold-start time (pod scheduled -> `/readyz` 200):** `_pending_ seconds`

## 2. Two-Tier Cost Analysis

* **Tier A (Always-on demo):** `k3s` on Spot EC2 (`t3.small`, 20 GB gp3) — estimated ~$12.55/month.
* **Tier B (Load-test weekend):** Managed EKS + Spot nodes + ALB — spun up for load testing, destroyed via `terraform destroy` immediately after.
* **Always-on EKS baseline avoided:** ~$148/month (~$73/month control plane alone).

## 3. Known Limitations

* Single-AZ demo cluster in `dev-k3s` (cost trade-off).
* Spot instance interruption risk (mitigated via readiness-probe draining + `preStop` sleep).
* CPU-based HPA is a lagging proxy for GPU saturation; KEDA queue-depth scaling is the production upgrade path.
