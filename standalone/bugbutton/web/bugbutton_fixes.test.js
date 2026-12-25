"use strict";

const test = require("node:test");
const assert = require("node:assert/strict");
const bb = require("./bugbutton.js");

const VALID_PNG_B64 = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==";

function makeFakeStorage() {
  const map = new Map();
  return {
    getItem(k) { return map.has(k) ? map.get(k) : null; },
    setItem(k, v) { map.set(k, String(v)); },
  };
}

test("makeId rejects invalid suffixes", () => {
  const date = new Date("2026-12-22T05:06:07Z");
  assert.equal(bb.makeId(date, "AB12"), "20261222-050607-ab12");
  for (const bad of ["../a", "ab", "abcde", "a_b!", 1234]) {
    assert.throws(() => bb.makeId(date, bad));
  }
});

test("redactString and capReport redact secrets in logs, note, and errors", () => {
  const jwt = "eyJ" + "hbGciOiJIUzI1NiJ9.eyJzdWIiOiIxIn0.signature123456";
  const gh = "ghp_" + "1234567890abcdefghij1234567890";
  assert.equal(bb.redactString(`Authorization: Bearer ${jwt}`), "Authorization: [removed]");
  assert.equal(bb.redactString("GET /api?api_key=secret&x=1"), "GET /api?api_key=[removed]&x=1");
  assert.equal(bb.redactString("Cookie: sid=abc; theme=dark"), "Cookie: [removed]");
  assert.equal(bb.redactString(`tok=${gh}`), "tok=[removed]");
  assert.equal(bb.redactString("score=42"), "score=42");

  const capped = bb.capReport({
    id: "20261222-050607-abcd",
    time: "2026-12-22T05:06:07Z",
    app: "demo",
    version: "1.0.0",
    note: "Bearer topsecret",
    logs: ["password=hunter2", "Authorization: Bearer abc"],
    capture_errors: ["failed https://a.test/?token=xyz"],
  });
  assert.equal(capped.note, "Bearer [removed]");
  assert.equal(capped.logs[0], "password=[removed]");
  assert.equal(capped.logs[1], "Authorization: [removed]");
  assert.equal(capped.capture_errors[0], "failed https://a.test/?token=[removed]");
});

test("saveToQueue removes sent entries first, drops oldest screenshots, and reports droppedUnsent", () => {
  const key = "bugbutton_queue_demo";
  const storage = makeFakeStorage();
  const existing = Array.from({ length: bb.MAX_QUEUE_ITEMS }, (_, i) => ({
    report: { id: `20261222-050607-00${String(i).padStart(2, "0")}` },
    sent: i === 2,
    screenshot: VALID_PNG_B64,
  }));
  const resSent = bb.saveToQueue(existing, {
    report: { id: "20261222-050607-0099" },
    screenshot: VALID_PNG_B64,
  }, storage, key);
  assert.equal(resSent.saved, true);
  assert.equal(resSent.droppedUnsent, 0);
  assert.equal(resSent.droppedScreenshot, false);
  assert.equal(resSent.queue.some((it) => it.report.id === "20261222-050607-0002"), false);

  const allUnsent = Array.from({ length: bb.MAX_QUEUE_ITEMS }, (_, i) => ({
    report: { id: `20261222-050607-00${String(i).padStart(2, "0")}` },
    screenshot: VALID_PNG_B64,
  }));
  const resUnsent = bb.saveToQueue(allUnsent, {
    report: { id: "20261222-050607-0099" },
    screenshot: VALID_PNG_B64,
  }, storage, key);
  assert.equal(resUnsent.droppedScreenshot, true);
  assert.equal(resUnsent.droppedUnsent, 0);
  assert.equal(resUnsent.queue.length, bb.MAX_QUEUE_ITEMS + 1);
  // Original array objects were not mutated.
  assert.equal(allUnsent[0].screenshot, VALID_PNG_B64);
});
