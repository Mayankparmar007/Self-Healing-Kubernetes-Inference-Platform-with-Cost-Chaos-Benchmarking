# InferOps Infrastructure & Cost Report

> **Environment:** AWS `ap-south-1` (`t3.micro` Free-Tier On-Demand, 1 vCPU, 909 MiB RAM + 2 GiB swap), `k3s v1.37.4+k3s1`, `NodePort 30080`, Prometheus pod-annotation scraping, `inferops-gateway` deployed from AWS ECR via GitHub Actions OIDC.

## 1. Latency, Reliability & Cost Benchmark (Measured)

| Load Stage | Requests | p50 (ms) | p95 (ms) | p99 (ms) | Error Rate | Replicas | Cost / 1k req |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **10 RPS** (30s) | 301 | 78.65 | 454.51 | 803.96 | **0.00%** | 1 (`cpu: 4%/60%`) | **$0.00** (Free Tier) |
| **50 RPS** (30s) | 1,500 | 67.26 | **109.29** | 418.49 | **0.00%** | 1 (`cpu: 24%/60%`) | **$0.00** (Free Tier) |
| **100 RPS** (30s) | 3,001 | 71.51 | **133.25** | 188.36 | **0.00%** | **1 → 2** (`cpu: 136%/60%`) | **$0.00** (Free Tier) |
| **50 RPS + Pod Kill (Chaos)** (45s) | 2,217 | 71.78 | 715.04 | 1,350.00 | **0.00%** | 2 active (3rd queued) | **$0.00** (Free Tier) |

* **Total live requests tested across AWS stages:** **7,019 requests**, **0 failed requests (0.00% error rate)**.
* **HPA Autoscaling Verified:** At 100 RPS, pod CPU hit `136%/60%` target and triggered HPA scale-out `1 → 2` replicas (later queueing replica #3).
* **Chaos Test Findings (`kubectl delete pod inferops-7d4d4dfc77-6hv67`):** `preStop` sleep (`5s`) + `/readyz` probe draining preserved **100% HTTP availability (`0/2,217` errors)** during pod deletion, though `p95` spiked to `715.04 ms` while the single-node `t3.micro` rescheduled pods (and replica #3 remained `Pending` due to 1 GB RAM memory limits; full `rollout status` timed out at `102.08s` waiting on that 3rd replica).

## 2. Two-Tier Cost Analysis

* **Measured AWS Cost Explorer (`2026-12-23` to `2026-12-25`):** **`$0.00`** (`NetUnblendedCost = $0`, `UnblendedCost = $0` across EC2, EBS, VPC, S3, DynamoDB, SNS).
* **Tier A Free-Tier Design (`k3s` on `t3.micro` + `NodePort`):** Avoids the `$73/month` managed EKS control plane and `~$18/month` AWS ALB entirely; `$0.00/month` within AWS 12-month Free Tier (`~$13–$14/month` post-Free-Tier vs `~$148/month` for always-on EKS).
* **Cleanup Practice:** Pre-existing unattached Elastic IPs (`4` idle EIPs in `eu-north-1` costing `$14.40–$14.88/month` in gross usage) were identified via Cost Explorer and released; `dev-k3s` is torn down with `terraform destroy` immediately after benchmarking.

## 3. Known Limitations

* Single-node, single-AZ `t3.micro` (909 MiB RAM) limits horizontal scaling beyond 2 active `inferops` + `prometheus-server` pods without memory contention (Grafana was removed from `t3.micro` to prevent swap thrashing).
* Tests measured the OpenAI-compatible gateway (`app/main.py` fallback path) on CPU; GPU token latency requires running `values-gpu-vllm.yaml` on a `g5.xlarge` spot node.
* CPU-based HPA is a lagging proxy for GPU inference; KEDA queue-depth scaling is the recommended production upgrade.
