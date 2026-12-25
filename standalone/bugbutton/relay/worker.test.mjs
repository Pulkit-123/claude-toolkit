import test from "node:test";
import assert from "node:assert/strict";
import { handleReport } from "./worker.js";
const MAX_BODY_BYTES = 2 * 1024 * 1024;
const RATE_LIMIT_MAX = 10;

const VALID_PNG_B64 = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==";

function validReport(overrides = {}) {
  return {
    schema: 1,
    id: "20261222-120000-ab12",
    time: "2026-12-22T12:00:00Z",
    app: "cards",
    version: "1.0.0",
    platform: "web",
    note: "score looks off",
    state: {},
    actions: [],
    logs: [],
    device: {},
    seed: null,
    capture_errors: [],
    truncated: [],
    ...overrides,
  };
}

function multipartRequest(fields, { method = "POST", path = "/report", headers = {} } = {}) {
  const boundary = "----testboundary";
  let body = "";
  for (const [name, value, extra = ""] of fields) {
    body += `--${boundary}\r\n`;
    body += `Content-Disposition: form-data; name="${name}"${extra}\r\n\r\n`;
    body += `${value}\r\n`;
  }
  body += `--${boundary}--\r\n`;
  return new Request(`https://relay.example${path}`, {
    method,
    headers: {
      "Content-Type": `multipart/form-data; boundary=${boundary}`,
      "CF-Connecting-IP": "1.2.3.4",
      ...headers,
    },
    body,
  });
}

function makeEnv(overrides = {}) {
  return {
    REPOS: JSON.stringify({ cards: "owner/cards-bug-reports" }),
    GITHUB_TOKEN: "ghp_test_token",
    ...overrides,
  };
}

test("rejects wrong path, method, and content-type", async () => {
  const buckets = new Map();
  const r404 = await handleReport(new Request("https://relay.example/other", { method: "POST" }), makeEnv(), { buckets });
  assert.equal(r404.status, 404);

  const r405 = await handleReport(new Request("https://relay.example/report", { method: "GET" }), makeEnv(), { buckets });
  assert.equal(r405.status, 405);

  const r415 = await handleReport(
    new Request("https://relay.example/report", {
      method: "POST",
      headers: { "Content-Type": "application/json", "CF-Connecting-IP": "2.2.2.2" },
      body: "{}",
    }),
    makeEnv(),
    { buckets }
  );
  assert.equal(r415.status, 415);
});

test("rejects body over 2 MB by Content-Length and while streaming", async () => {
  const buckets = new Map();
  const bigDeclared = new Request("https://relay.example/report", {
    method: "POST",
    headers: {
      "Content-Type": "multipart/form-data; boundary=abc",
      "Content-Length": String(MAX_BODY_BYTES + 1),
      "CF-Connecting-IP": "3.3.3.3",
    },
    body: "x",
  });
  assert.equal((await handleReport(bigDeclared, makeEnv(), { buckets })).status, 413);

  const stream = new ReadableStream({
    start(controller) {
      controller.enqueue(new Uint8Array(MAX_BODY_BYTES + 10));
      controller.close();
    },
  });
  const streamed = new Request("https://relay.example/report", {
    method: "POST",
    headers: {
      "Content-Type": "multipart/form-data; boundary=abc",
      "CF-Connecting-IP": "3.3.3.4",
    },
    body: stream,
    duplex: "half",
  });
  assert.equal((await handleReport(streamed, makeEnv(), { buckets })).status, 413);
});

test("rejects invalid report schema, unknown app, invalid png prefix, and extra fields", async () => {
  const buckets = new Map();
  const badSchema = multipartRequest([["report", JSON.stringify(validReport({ schema: 2 }))]], {
    headers: { "CF-Connecting-IP": "4.0.0.1" },
  });
  assert.equal((await handleReport(badSchema, makeEnv(), { buckets })).status, 400);

  const unknownApp = multipartRequest([["report", JSON.stringify(validReport({ app: "evil" }))]], {
    headers: { "CF-Connecting-IP": "4.0.0.2" },
  });
  assert.equal((await handleReport(unknownApp, makeEnv(), { buckets })).status, 403);

  const badShot = multipartRequest(
    [
      ["report", JSON.stringify(validReport())],
      ["screenshot", "not-a-png-prefix"],
    ],
    { headers: { "CF-Connecting-IP": "4.0.0.3" } }
  );
  assert.equal((await handleReport(badShot, makeEnv(), { buckets })).status, 400);

  const extraField = multipartRequest(
    [
      ["report", JSON.stringify(validReport())],
      ["extra", "nope"],
    ],
    { headers: { "CF-Connecting-IP": "4.0.0.4" } }
  );
  assert.equal((await handleReport(extraField, makeEnv(), { buckets })).status, 400);

  const fileField = multipartRequest(
    [
      ["report", JSON.stringify(validReport())],
      ["screenshot", VALID_PNG_B64, '; filename="shot.png"'],
    ],
    { headers: { "CF-Connecting-IP": "4.0.0.5" } }
  );
  assert.equal((await handleReport(fileField, makeEnv(), { buckets })).status, 400);
});

test("enforces per-IP rate limiting", async () => {
  const buckets = new Map();
  const fakeFetch = async () => new Response("{}", { status: 201 });
  for (let i = 0; i < RATE_LIMIT_MAX; i += 1) {
    const req = multipartRequest([["report", JSON.stringify(validReport())]], {
      headers: { "CF-Connecting-IP": "9.9.9.9" },
    });
    const res = await handleReport(req, makeEnv(), { buckets, nowMs: 1000, fetchFn: fakeFetch });
    assert.equal(res.status, 201);
  }
  const blocked = multipartRequest([["report", JSON.stringify(validReport())]], {
    headers: { "CF-Connecting-IP": "9.9.9.9" },
  });
  const res = await handleReport(blocked, makeEnv(), { buckets, nowMs: 1000, fetchFn: fakeFetch });
  assert.equal(res.status, 429);
});

test("commits report, raw base64 screenshot, page html, opens issue, returns minimal ok", async () => {
  const calls = [];
  const fakeFetch = async (url, init) => {
    calls.push({ url, method: init.method, body: JSON.parse(init.body) });
    return new Response("{}", { status: 201 });
  };
  const req = multipartRequest([
    ["report", JSON.stringify(validReport())],
    ["screenshot", VALID_PNG_B64],
    ["page", "<!doctype html><html><body>hi</body></html>"],
  ]);
  const res = await handleReport(req, makeEnv(), { buckets: new Map(), fetchFn: fakeFetch });
  assert.equal(res.status, 201);
  const payload = await res.json();
  assert.deepEqual(payload, { ok: true, delivered: true, id: "20261222-120000-ab12" });

  assert.equal(calls.length, 5);
  assert.match(calls[0].url, /reports\/20261222-120000-ab12\/report\.json$/);
  assert.match(calls[1].url, /reports\/20261222-120000-ab12\/screenshot\.png$/);
  assert.equal(calls[1].body.content, VALID_PNG_B64);
  assert.match(calls[2].url, /reports\/20261222-120000-ab12\/page\.html$/);
  assert.match(calls[3].url, /\/repos\/owner\/cards-bug-reports\/issues$/);
  assert.match(calls[4].url, /reports\/20261222-120000-ab12\/issue\.txt$/);
});

test("returns 502 when GitHub upstream fails", async () => {
  const fakeFetch = async () => new Response("err", { status: 500 });
  const req = multipartRequest([["report", JSON.stringify(validReport())]]);
  const res = await handleReport(req, makeEnv(), { buckets: new Map(), fetchFn: fakeFetch });
  assert.equal(res.status, 502);
});
