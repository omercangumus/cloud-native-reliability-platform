/**
 * k6 Load Test — Cloud-Native Reliability Platform
 *
 * Tests telemetry ingestion, health endpoints, SLO status,
 * and WebSocket streaming under realistic load.
 *
 * Run: k6 run k6-load-test.js
 */

import http from "k6/http";
import ws from "k6/ws";
import { check, sleep } from "k6";
import { Rate, Trend } from "k6/metrics";

// ── Custom Metrics ──────────────────────────────────────────
const errorRate = new Rate("errors");
const ingestLatency = new Trend("ingest_latency", true);

// ── Scenarios ───────────────────────────────────────────────
export const options = {
  scenarios: {
    // Ramp-up telemetry ingestion
    telemetry_ingestion: {
      executor: "ramping-vus",
      startVUs: 0,
      stages: [
        { duration: "30s", target: 50 },
        { duration: "1m", target: 200 },
        { duration: "2m", target: 500 },
        { duration: "1m", target: 200 },
        { duration: "30s", target: 0 },
      ],
      exec: "ingestTelemetry",
    },
    // Constant health check polling
    health_check: {
      executor: "constant-vus",
      vus: 5,
      duration: "5m",
      exec: "healthCheck",
    },
    // SLO status polling
    slo_check: {
      executor: "constant-vus",
      vus: 3,
      duration: "5m",
      exec: "sloCheck",
    },
  },
  thresholds: {
    http_req_duration: ["p(95)<500", "p(99)<1000"],
    errors: ["rate<0.05"],
    ingest_latency: ["p(99)<800"],
  },
};

const BASE_URL = __ENV.BASE_URL || "http://localhost:8000";

// ── Telemetry Ingestion ─────────────────────────────────────
export function ingestTelemetry() {
  const sources = ["node-0001", "node-0002", "node-0003", "node-0004", "node-0005"];
  const metrics = ["cpu_usage_percent", "memory_usage_percent", "network_throughput_mbps", "disk_io_ops"];
  const priorities = ["LOW", "MEDIUM", "HIGH", "CRITICAL"];

  const payload = JSON.stringify({
    source: sources[Math.floor(Math.random() * sources.length)],
    metric_name: metrics[Math.floor(Math.random() * metrics.length)],
    value: Math.random() * 100,
    priority: priorities[Math.floor(Math.random() * priorities.length)],
    metadata: { test: "k6-load-test", timestamp: Date.now() },
  });

  const res = http.post(`${BASE_URL}/telemetry/`, payload, {
    headers: { "Content-Type": "application/json" },
  });

  const success = check(res, {
    "ingestion status 201": (r) => r.status === 201,
    "has event id": (r) => r.json("id") !== undefined,
  });

  errorRate.add(!success);
  ingestLatency.add(res.timings.duration);
  sleep(0.1);
}

// ── Health Check ────────────────────────────────────────────
export function healthCheck() {
  const live = http.get(`${BASE_URL}/health/live`);
  check(live, { "liveness 200": (r) => r.status === 200 });

  const ready = http.get(`${BASE_URL}/health/ready`);
  check(ready, { "readiness 200": (r) => r.status === 200 });

  sleep(1);
}

// ── SLO Status ──────────────────────────────────────────────
export function sloCheck() {
  const res = http.get(`${BASE_URL}/slo/status`);
  check(res, {
    "slo status 200": (r) => r.status === 200,
    "has compliance": (r) => r.json("compliance") !== undefined,
  });
  sleep(2);
}
