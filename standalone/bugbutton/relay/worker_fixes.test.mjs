import test from "node:test";
import assert from "node:assert/strict";
import { handleReport, parseMultipart, redactNote, validateScreenshotBase64, resolveRepo, readBodyCapped } from "./worker.js";

function validReport(overrides = {}) {
  return {
    schema: 1,
    id: "20261222-120000-ab12",
    time: "2026-12-22T12:00:00Z",
    app: "cards",
    version: "1.0.0",
    platform: "web",
    note: "Authorization: Bearer secret123\nline2",
    ...overrides,
  };
}

function multipartRequest(fields) {
  const boundary = "----testboundary";
  let body = "";
  for (const [name, value] of fields) {
    body += `--${boundary}\r\nContent-Disposition: form-data; name="${name}"\r\n\r\n${value}\r\n`;
  }
  body += `--${boundary}--\r\n`;
  return new Request("https://relay.example/report", {
    method: "POST",
    headers: {
      "Content-Type": `multipart/form-data; boundary=${boundary}`,
      "CF-Connecting-IP": "8.8.8.8",
    },
    body,
  });
}

test("rejects malformed content-type, content-length, unquoted filename, and truncated multipart", async () => {
  const req = new Request("https://relay.example/report", {
    method: "POST",
    headers: { "Content-Type": "multipart/form-dataevil; boundary=abc", "CF-Connecting-IP": "8.1.1.1" },
    body: "x",
  });
  assert.equal((await handleReport(req, {}, { buckets: new Map() })).status, 415);

  const badLen = await readBodyCapped(new Request("https://relay.example/report", {
    method: "POST",
    headers: { "Content-Length": "1e3" },
    body: "x",
  }));
  assert.equal(badLen.status, 400);

  const unquotedFile = new TextEncoder().encode(
    '--abc\r\nContent-Disposition: form-data; name="report"; filename=x.txt\r\n\r\n{}\r\n--abc--\r\n'
  );
  assert.equal(parseMultipart(unquotedFile, "multipart/form-data; boundary=abc").status, 400);

  const truncated = new TextEncoder().encode(
    '--abc\r\nContent-Disposition: form-data; name="report"\r\n\r\n{}\r\n--abc'
  );
  assert.equal(parseMultipart(truncated, "multipart/form-data; boundary=abc").status, 400);
});

test("rejects truncated screenshot base64 and array repo config", () => {
  assert.equal(validateScreenshotBase64("iVBORw0KGgoA").ok, true);
  assert.equal(validateScreenshotBase64("iVBORw0KGgo").ok, false);
  assert.equal(resolveRepo(["cards"], "cards").status, 403);
});

test("redacts secrets in issue note and returns 502 when fetch throws", async () => {
  assert.equal(redactNote("Bearer secret"), "Bearer [removed]");
  const calls = [];
  const fakeFetch = async (url, init) => {
    calls.push({ url, body: JSON.parse(init.body) });
    return new Response("{}", { status: 201 });
  };
  const env = { REPOS: JSON.stringify({ cards: "owner/cards-bug-reports" }), GITHUB_TOKEN: "ghp_tok" };
  const res = await handleReport(
    multipartRequest([["report", JSON.stringify(validReport())]]),
    env,
    { buckets: new Map(), fetchFn: fakeFetch }
  );
  assert.equal(res.status, 201);
  const issue = calls[1].body;
  assert.ok(!issue.title.includes("secret123"));
  assert.ok(!issue.title.includes("\n"));
  assert.ok(!issue.body.includes("secret123"));

  const throwingFetch = async () => { throw new Error("network reset"); };
  const res502 = await handleReport(
    multipartRequest([["report", JSON.stringify(validReport())]]),
    env,
    { buckets: new Map(), fetchFn: throwingFetch }
  );
  assert.equal(res502.status, 502);
});
