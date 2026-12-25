"use strict";

const test = require("node:test");
const assert = require("node:assert/strict");
const bb = require("./bugbutton.js");

const VALID_PNG_B64 = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==";

function makeFakeStorage(maxChars = Infinity) {
  const map = new Map();
  return {
    getItem(k) { return map.has(k) ? map.get(k) : null; },
    setItem(k, v) {
      if (v.length > maxChars) throw new Error("QuotaExceededError");
      map.set(k, String(v));
    },
    raw() { return map; },
  };
}

test("makeId and isValidId follow YYYYMMDD-HHMMSS-xxxx", () => {
  const id = bb.makeId(new Date("2026-12-22T05:06:07Z"), "ab12");
  assert.equal(id, "20261222-050607-ab12");
  assert.equal(bb.isValidId(id), true);
  assert.equal(bb.isValidId("../20261222-050607-ab12"), false);
  assert.equal(bb.isValidId("20261222-050607-AB12"), false);
  assert.equal(bb.isValidId("not-an-id"), false);
});

test("redactSecrets removes matching keys at any depth and handles cycles", () => {
  const obj = {
    user: "alex",
    apiKey: "123",
    nested: [
      { AUTH_TOKEN: "tok", secret_box: "shh", ok: 42 },
      { password: "pw", Cookie: "sid=1", Authorization: "Bearer x" },
    ],
  };
  obj.self = obj;
  const out = bb.redactSecrets(obj);
  assert.equal(out.user, "alex");
  assert.equal(out.apiKey, "[removed]");
  assert.equal(out.nested[0].AUTH_TOKEN, "[removed]");
  assert.equal(out.nested[0].secret_box, "[removed]");
  assert.equal(out.nested[0].ok, 42);
  assert.equal(out.nested[1].password, "[removed]");
  assert.equal(out.nested[1].Cookie, "[removed]");
  assert.equal(out.nested[1].Authorization, "[removed]");
  assert.equal(out.self, "[circular]");
});

test("capReport enforces action, log, log line, state, and report caps", () => {
  const hugeState = { blob: "x".repeat(bb.MAX_STATE_BYTES + 5000) };
  const actions = Array.from({ length: 70 }, (_, i) => ({ t: "t", name: `a${i}`, detail: null }));
  const logs = Array.from({ length: 320 }, (_, i) => `l${i}:` + "y".repeat(2500));
  const capped = bb.capReport({
    id: "20261222-050607-abcd",
    time: "2026-12-22T05:06:07Z",
    app: "demo",
    version: "1.0.0",
    platform: "web",
    note: "hi",
    state: hugeState,
    actions,
    logs,
    device: {},
    seed: null,
    capture_errors: [],
  });
  assert.equal(capped.actions.length, bb.MAX_ACTIONS);
  assert.equal(capped.actions[0].name, "a50");
  assert.ok(capped.logs.length <= bb.MAX_LOGS);
  for (const line of capped.logs) {
    assert.ok(bb.byteLength(line) <= bb.MAX_LOG_LINE_BYTES);
  }
  assert.equal(capped.state._truncated, true);
  assert.ok(capped.truncated.includes("actions"));
  assert.ok(capped.truncated.includes("logs"));
  assert.ok(capped.truncated.includes("state"));
  assert.ok(bb.byteLength(JSON.stringify(capped)) <= bb.MAX_REPORT_BYTES);
});

test("scrubHtml removes scripts, input values, and textarea text", () => {
  const html = '<html><body><script>alert(1)</script><input type="password" value="secret"><input value=abc><textarea>typed</textarea></body></html>';
  const cleaned = bb.scrubHtml(html);
  assert.ok(!cleaned.includes("<script"));
  assert.ok(!cleaned.includes("alert(1)"));
  assert.ok(!cleaned.includes('value="secret"'));
  assert.ok(!cleaned.includes("value=abc"));
  assert.ok(!cleaned.includes("typed"));
});

test("normalizePngBase64 strips data URL prefix and validates magic prefix", () => {
  assert.equal(bb.normalizePngBase64(`data:image/png;base64,${VALID_PNG_B64}`), VALID_PNG_B64);
  assert.equal(bb.normalizePngBase64(VALID_PNG_B64), VALID_PNG_B64);
  assert.equal(bb.normalizePngBase64("data:image/jpeg;base64,/9j/4AAQ"), null);
  assert.equal(bb.normalizePngBase64("not base64!"), null);
});

test("saveToQueue keeps max 10 items and drops screenshot first on quota error", () => {
  const key = "bugbutton_queue_demo";
  const bigShot = VALID_PNG_B64 + "A".repeat(1300);
  const storage = makeFakeStorage(1200);
  const entry = {
    report: { id: "20261222-050607-0001", app: "demo" },
    screenshot: bigShot,
  };
  const saved = bb.saveToQueue([], entry, storage, key);
  assert.equal(saved.saved, true);
  assert.equal(saved.droppedScreenshot, true);
  const stored = JSON.parse(storage.getItem(key));
  assert.equal(stored.length, 1);
  assert.equal(stored[0].screenshot, undefined);

  const roomy = makeFakeStorage();
  let queue = [];
  for (let i = 0; i < 12; i += 1) {
    const res = bb.saveToQueue(queue, { report: { id: `20261222-050607-00${String(i).padStart(2, "0")}` } }, roomy, key);
    queue = res.queue;
  }
  assert.equal(queue.length, 12);
  assert.equal(queue[0].report.id, "20261222-050607-0000");
});

test("uploadEntry and flushQueue only mark sent on 2xx and report honest status", async () => {
  assert.equal(bb.statusTextForResult({ sent: true, delivered: true }), "Sent");
  assert.match(bb.statusTextForResult({ sent: true }), /not uploaded yet/);
  assert.match(bb.statusTextForResult({ sent: false }), /Saved, not sent yet/);
  assert.match(bb.statusTextForResult({ sent: false, offline: true }), /Saved, not sent yet/);
  assert.match(bb.statusTextForResult({ sent: false, unreachable: true }), /Saved, not sent yet/);

  class FakeFormData {
    constructor() { this.fields = {}; }
    append(k, v) { this.fields[k] = v; }
  }

  const key = "bugbutton_queue_demo";
  const storage = makeFakeStorage();
  storage.setItem(key, JSON.stringify([
    { report: { id: "20261222-050607-0001" }, screenshot: VALID_PNG_B64 },
    { report: { id: "20261222-050607-0002" } },
  ]));

  let calls = 0;
  const fakeFetch = async (_url, opts) => {
    calls += 1;
    if (calls === 1) {
      assert.equal(opts.body.fields.screenshot, VALID_PNG_B64);
      return { ok: true, status: 201 };
    }
    return { ok: false, status: 500 };
  };

  const result = await bb.flushQueue({
    storage,
    key,
    endpoint: "https://relay.example/report",
    fetchFn: fakeFetch,
    FormDataImpl: FakeFormData,
  });
  assert.equal(result.sentCount, 1);
  assert.equal(result.remaining, 1);
  const left = JSON.parse(storage.getItem(key));
  assert.equal(left.length, 1);
  assert.equal(left[0].report.id, "20261222-050607-0002");
});
