# Grafana / Prometheus Histogram Queries

Use histogram quantiles (not averages) so tail latency spikes are visible:

- **Request Rate (RPS):**
  ```promql
  sum(rate(inferops_requests_total[1m]))
  ```

- **p50 Latency (ms):**
  ```promql
  histogram_quantile(0.50, sum(rate(inferops_request_duration_seconds_bucket[1m])) by (le)) * 1000
  ```

- **p95 Latency (ms) — Primary SLO (target < 400ms):**
  ```promql
  histogram_quantile(0.95, sum(rate(inferops_request_duration_seconds_bucket[1m])) by (le)) * 1000
  ```

- **p99 Latency (ms):**
  ```promql
  histogram_quantile(0.99, sum(rate(inferops_request_duration_seconds_bucket[1m])) by (le)) * 1000
  ```

- **5xx Error Rate (%):**
  ```promql
  100 * sum(rate(inferops_requests_total{status=~"5.."}[1m])) / sum(rate(inferops_requests_total[1m]))
  ```
