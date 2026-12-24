import http from "k6/http";
import { check } from "k6";

const BASE_URL = __ENV.TARGET_URL || "http://localhost:8000";
const MODE = __ENV.LOAD_MODE || "ramp"; // "ramp" | "steady" | "chaos"
const STAGE_DURATION = __ENV.STAGE_DURATION || "3m";
const TARGET_RPS = Number(__ENV.TARGET_RPS || 50);

function buildOptions() {
  if (MODE === "chaos" || MODE === "steady") {
    return {
      scenarios: {
        steady_rps: {
          executor: "constant-arrival-rate",
          rate: TARGET_RPS,
          timeUnit: "1s",
          duration: STAGE_DURATION,
          preAllocatedVUs: 30,
          maxVUs: 150,
        },
      },
      thresholds: {
        http_req_duration: ["p(95)<400"],
        http_req_failed: ["rate<0.005"],
      },
    };
  }
  return {
    scenarios: {
      stepped_ramp: {
        executor: "ramping-arrival-rate",
        startRate: 1,
        timeUnit: "1s",
        preAllocatedVUs: 40,
        maxVUs: 150,
        stages: [
          { target: 10, duration: STAGE_DURATION },
          { target: 50, duration: STAGE_DURATION },
          { target: 100, duration: STAGE_DURATION },
        ],
      },
    },
    thresholds: {
      http_req_duration: ["p(95)<400"],
      http_req_failed: ["rate<0.005"],
    },
  };
}

export const options = buildOptions();

const payload = JSON.stringify({
  model: "tinysql",
  messages: [
    {
      role: "user",
      content: "Rank top 5 sellers in SP by delivered order revenue.",
    },
  ],
  temperature: 0.0,
});

const params = {
  headers: { "Content-Type": "application/json" },
};

export default function () {
  const res = http.post(`${BASE_URL}/v1/chat/completions`, payload, params);
  check(res, {
    "status is 200": (r) => r.status === 200,
    "has choices": (r) => r.json("choices.0.message.content") !== undefined,
  });
}
