"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const bb = require("./bugbutton.js");

function memory(list) {
  const data = { q: JSON.stringify(list) };
  return { getItem: (k) => data[k] || null, setItem: (k, v) => { data[k] = v; } };
}
const entry = (n) => ({ report: { id: `20261223-080000-000${n}` } });
const read = (storage) => JSON.parse(storage.getItem("q"));
class Form { append() {} }

test("a report saved while older ones are re-sending survives", async () => {
  const storage = memory([entry(1)]);
  const fetchFn = async () => {
    storage.setItem("q", JSON.stringify([...read(storage), entry(2)]));
    return { ok: true, status: 201 };
  };
  await bb.flushQueue({ storage, key: "q", endpoint: "/r", fetchFn, FormDataImpl: Form });
  assert.deepEqual(read(storage).map((it) => it.report.id), [entry(2).report.id]);
});

test("the same report is only in the air once", async () => {
  let posts = 0;
  const fetchFn = async () => { posts += 1; return { ok: true }; };
  await Promise.all([1, 2, 3].map(() => bb.uploadEntry(entry(3), "/r", fetchFn, Form)));
  assert.equal(posts, 1);
});

test("an oversized report is marked failed and never re-sent", async () => {
  const storage = memory([{ ...entry(4), screenshot: "A".repeat(3 * 1024 * 1024) }]);
  let posts = 0;
  const options = { storage, key: "q", endpoint: "/r", FormDataImpl: Form, fetchFn: async () => { posts += 1; return { ok: true }; } };
  await bb.flushQueue(options);
  await bb.flushQueue(options);
  assert.equal(posts, 0);
  assert.equal(read(storage)[0].failed, "too large to send");
});

test("the status names the reason", async () => {
  const reply = (status, error) => async () => ({ ok: false, status, json: async () => ({ error }) });
  const token = await bb.uploadEntry(entry(5), "/r", reply(502, "github token rejected"), Form);
  assert.match(bb.statusTextForResult(token), /token has expired/);
  const down = await bb.uploadEntry(entry(6), "/r", async () => { throw new TypeError("x"); }, Form);
  assert.match(bb.statusTextForResult(down), /cannot reach the upload server/);
});

test("passwords inside addresses are removed", () => {
  assert.equal(bb.redactString("postgres://u:hunter2@h/db"), "postgres://[removed]@h/db");
});

test("Share is offered only when the app's own server holds the report", () => {
  const page = { protocol: "http:", hostname: "127.0.0.1" };
  const { canShareFrom } = require("./bugbutton.js");
  assert.equal(canShareFrom(page, "/bugs"), true);
  assert.equal(canShareFrom(page, "http://127.0.0.1:8080/bugs"), true);
  assert.equal(canShareFrom(page, "https://relay.example/report"), false);
  assert.equal(canShareFrom(page, ""), false);
  assert.equal(canShareFrom({ protocol: "file:", hostname: "" }, "/bugs"), false);
});
