import assert from "node:assert/strict";
import { test } from "node:test";
import { MANY, reshape } from "../lib/data.mjs";

const spec = { lists: ["rows", "old"], textFields: ["title"] };
const payload = { rows: [{ id: "a", title: "t" }, { id: "b", title: "u" }], old: [{ id: "c", title: "v" }] };

test("data shapes: empty, one, many with unique ids, odd text; the input is left alone", () => {
  assert.deepEqual(reshape(payload, "empty", spec, []), { rows: [], old: [] });
  assert.equal(reshape(payload, "one", spec, []).rows.length, 1);
  const many = reshape(payload, "many", spec, []).rows;
  assert.equal(many.length, MANY);
  assert.equal(new Set(many.map((r) => r.id)).size, MANY);
  assert.deepEqual(reshape(payload, "naughty", spec, ["x", "y"]).old[0].title, "x");
  assert.ok(reshape(payload, "long", spec, []).rows[0].title.length > 400);
  assert.equal(payload.rows[0].title, "t");
  assert.throws(() => reshape(payload, "typo", spec, []));
});
