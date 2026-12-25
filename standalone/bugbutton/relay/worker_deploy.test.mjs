import test from "node:test";
import assert from "node:assert/strict";
import * as worker from "./worker.js";

const REPORT = JSON.stringify({ schema: 1, id: "20261223-010000-ab12", app: "cards", platform: "web", note: "x" });
const ENV = { REPOS: '{"cards":"o/r"}', GITHUB_TOKEN: "t" };

function post() {
  const form = new FormData();
  form.append("report", REPORT);
  return new Request("https://relay.example/report", { method: "POST", body: form });
}

test("exports only what the Workers runtime accepts", () => {
  for (const [name, value] of Object.entries(worker)) {
    assert.ok(["function", "object"].includes(typeof value), name);
  }
});

test("replies can be read by a web app on another origin", async () => {
  const res = await worker.handleReport(post(), ENV, { buckets: new Map(), fetchFn: async () => ({ ok: true }) });
  assert.equal(res.status, 201);
  assert.equal(res.headers.get("Access-Control-Allow-Origin"), "*");
});

test("a retry finishes when report.json was already stored", async () => {
  const fetchFn = async (url, init = {}) => (url.endsWith("report.json") && init.method === "PUT" ? { ok: false, status: 422 } : { ok: !url.endsWith("issue.txt") || init.method === "PUT" });
  const res = await worker.handleReport(post(), ENV, { buckets: new Map(), fetchFn });
  assert.equal(res.status, 201);
});

test("sending the same report again opens no second issue", async () => {
  const files = new Set();
  let issues = 0;
  const fetchFn = async (url, init) => {
    if (url.endsWith("/issues")) { issues += 1; return { ok: true, status: 201 }; }
    if (init.method === "GET") return { ok: files.has(url), status: files.has(url) ? 200 : 404 };
    if (files.has(url)) return { ok: false, status: 422 };
    files.add(url);
    return { ok: true, status: 201 };
  };
  for (let i = 0; i < 3; i += 1) {
    const res = await worker.handleReport(post(), ENV, { buckets: new Map(), fetchFn });
    assert.equal(res.status, 201);
  }
  assert.equal(issues, 1);
});

test("each upstream failure says its own reason", async () => {
  const cases = [[401, "github token rejected"], [404, "github repo not found"], [500, "upstream failed"]];
  for (const [status, reason] of cases) {
    const res = await worker.handleReport(post(), ENV, { buckets: new Map(), fetchFn: async () => ({ ok: false, status }) });
    assert.equal((await res.json()).error, reason);
  }
  const down = async () => { throw new Error("net"); };
  const res = await worker.handleReport(post(), ENV, { buckets: new Map(), fetchFn: down });
  assert.equal((await res.json()).error, "github unreachable");
});
