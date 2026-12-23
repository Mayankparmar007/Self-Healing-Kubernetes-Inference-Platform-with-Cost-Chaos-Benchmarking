import http from "k6/http";
import { check } from "k6";

const BASE_URL = __ENV.TARGET_URL || "http://localhost:8000";
const MODE = __ENV.LOAD_MODE || "ramp"; // "ramp" | "chaos"

export const options =
  MODE === "chaos"
    ? {
        scenarios: {
          steady_50_rps: {
            executor: "constant-arrival-rate",
            rate: 50,
            timeUnit: "1s",
            duration: "3m",
            preAllocatedVUs: 30,
            maxVUs: 100,
          },
        },
        thresholds: {
          http_req_duration: ["p(95)<400"],
          http_req_failed: ["rate<0.005"],
        },
      }
    : {
        scenarios: {
          stepped_ramp: {
            executor: "ramping-arrival-rate",
            startRate: 1,
            timeUnit: "1s",
            preAllocatedVUs: 40,
            maxVUs: 150,
            stages: [
              { target: 10, duration: "3m" },
              { target: 50, duration: "3m" },
              { target: 100, duration: "3m" },
            ],
          },
        },
        thresholds: {
          http_req_duration: ["p(95)<400"],
          http_req_failed: ["rate<0.005"],
        },
      };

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
