import assert from "node:assert/strict";
import { test } from "node:test";
import { MAX_REPORT_CHARS, compareGuard, dedupe, guardEntries, prng, renderReport } from "../lib/pure.mjs";

const project = {
  expected: { tabs: ["A", "B"], maxSeconds: 10 },
  checks: [{ id: "tabs", js: "E => null" }],
  flows: [],
  routes: ["/"],
};
const take = (seed) => { const r = prng(seed); return Array.from({ length: 20 }, r); };

test("the same seed gives the same sequence, another seed does not", () => {
  assert.deepEqual(take(7), take(7));
  assert.notDeepEqual(take(7), take(8));
});

test("guard: unchanged project passes, key order does not matter", () => {
  const lock = guardEntries(project);
  const reordered = { ...project, expected: { maxSeconds: 10, tabs: ["A", "B"] } };
  assert.equal(compareGuard(reordered, lock).ok, true);
});

test("guard: a changed expected value fails loudly", () => {
  const lock = guardEntries(project);
  const edited = { ...project, expected: { ...project.expected, maxSeconds: 60 } };
  const guard = compareGuard(edited, lock);
  assert.equal(guard.ok, false);
  assert.deepEqual(guard.changed, ["expected.maxSeconds"]);
  assert.match(renderReport({ title: "t", guard, failures: [], notTested: [] }), /EXPECTED VALUES CHANGED/);
});

test("guard: removing or weakening an approved check or route fails; adding one does not", () => {
  const lock = guardEntries(project);
  assert.deepEqual(compareGuard({ ...project, checks: [] }, lock).removed, ["checks.tabs"]);
  assert.equal(compareGuard({ ...project, checks: [{ id: "tabs", js: "E => ''" }] }, lock).ok, false);
  assert.equal(compareGuard({ ...project, routes: [] }, lock).ok, false);
  const more = compareGuard({ ...project, checks: [...project.checks, { id: "new", js: "x" }] }, lock);
  assert.equal(more.ok, true);
  assert.deepEqual(more.added, ["checks.new"]);
});

test("guard: with no approval it says so", () => {
  const guard = compareGuard(project, null);
  assert.match(renderReport({ title: "t", guard, failures: [], notTested: [] }), /NOT APPROVED/);
});

test("dedupe merges failures that differ only in numbers and keeps the first repro", () => {
  const out = dedupe([
    { check: "c", message: "row 12 broke", where: "walk", repro: "first" },
    { check: "c", message: "row 40 broke", where: "data", repro: "second" },
    { check: "d", message: "row 12 broke", where: "walk" },
  ]);
  assert.equal(out.length, 2);
  assert.equal(out[0].count, 2);
  assert.equal(out[0].repro, "first");
  assert.deepEqual(out[0].where, ["walk", "data"]);
});

test("report stays under the cap, keeps NOT TESTED and counts what it cut", () => {
  const failures = Array.from({ length: 500 }, (_, i) => ({ check: `c${i}`, message: "x".repeat(900), where: ["walk"], count: 1, repro: "y".repeat(900) }));
  const report = renderReport({ title: "t", guard: null, failures, notTested: ["load"] });
  assert.ok(report.length <= MAX_REPORT_CHARS);
  assert.ok(report.split("\n").length <= 60);
  assert.match(report, /\+488 more/);
  assert.match(report, /NOT TESTED:\n- load/);
});
