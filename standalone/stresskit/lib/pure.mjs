// Pure logic: seeded randomness, the expected-value guard, de-duplication and the report. No I/O.
import { createHash } from "node:crypto";

export const MAX_REPORT_CHARS = 8000;
export const MAX_FAILURES_SHOWN = 12;

// mulberry32: small, seedable, good enough to pick actions.
export function prng(seed) {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = Math.imul(a ^ (a >>> 15), a | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

export const pick = (rand, list) => list[Math.floor(rand() * list.length)];

function canonical(value) {
  if (Array.isArray(value)) return `[${value.map(canonical).join(",")}]`;
  if (value && typeof value === "object") {
    return `{${Object.keys(value).sort().map((k) => `${JSON.stringify(k)}:${canonical(value[k])}`).join(",")}}`;
  }
  return JSON.stringify(value) ?? "null";
}

const hash = (value) => createHash("sha256").update(canonical(value)).digest("hex").slice(0, 16);

// Everything whose change could turn a failing run into a passing one, by name.
export function guardEntries(project) {
  const entries = {};
  for (const [key, value] of Object.entries(project.expected || {})) entries[`expected.${key}`] = hash(value);
  for (const list of ["checks", "flows"]) {
    for (const item of project[list] || []) entries[`${list}.${item.id}`] = hash(item);
  }
  for (const key of ["app", "routes", "api", "data", "walk"]) {
    if (project[key] !== undefined) entries[`config.${key}`] = hash(project[key]);
  }
  return entries;
}

// Additions are allowed (and listed); a change or removal of an approved entry is a loud failure.
export function compareGuard(project, lock) {
  const now = guardEntries(project);
  if (!lock) return { approved: false, changed: [], removed: [], added: [], ok: true };
  const changed = Object.keys(lock).filter((k) => k in now && now[k] !== lock[k]);
  const removed = Object.keys(lock).filter((k) => !(k in now));
  const added = Object.keys(now).filter((k) => !(k in lock));
  return { approved: true, changed, removed, added, ok: !changed.length && !removed.length };
}

const normalise = (text) => String(text)
  .replace(/https?:\/\/127\.0\.0\.1:\d+/g, "")
  .replace(/"[^"]*"/g, '"_"')
  .replace(/\d+/g, "N")
  .slice(0, 300);

export function dedupe(failures) {
  const seen = new Map();
  for (const f of failures) {
    const key = `${f.check}|${normalise(f.message)}`;
    const first = seen.get(key);
    if (first) {
      first.count += 1;
      if (!first.where.includes(f.where)) first.where.push(f.where);
    } else seen.set(key, { ...f, count: 1, where: [f.where] });
  }
  return [...seen.values()];
}

const clip = (text, n) => {
  const flat = String(text).replace(/\s+/g, " ").trim();
  return flat.length > n ? `${flat.slice(0, n - 1)}…` : flat;
};

function guardLines(guard) {
  if (!guard) return [];
  if (!guard.ok) {
    return ["!!! EXPECTED VALUES CHANGED SINCE APPROVAL. THIS RUN PROVES NOTHING UNTIL A PERSON RUNS `stress approve`. !!!",
      clip(`changed: ${guard.changed.join(", ") || "none"}; removed: ${guard.removed.join(", ") || "none"}`, 600)];
  }
  if (!guard.approved) return ["Expected values: NOT APPROVED yet (a person runs `stress approve`; until then changes are not detected)."];
  const added = guard.added.length ? ` New since approval, unapproved: ${guard.added.join(", ")}.` : "";
  return [clip(`Expected values: match the approved ones.${added}`, 600)];
}

function failureLines(f, index) {
  const lines = [
    clip(`${index + 1}. [${f.check}] ${f.message}`, 260),
    clip(`   in: ${f.where.slice(0, 4).join(", ")}${f.where.length > 4 ? ", …" : ""} (x${f.count})`, 160),
  ];
  if (f.repro) lines.push(clip(`   repro: ${f.repro}`, 260));
  return lines;
}

// failures: already de-duplicated. The footer (what was not tested) is always kept.
export function renderReport({ title, guard, failures, notTested, notes = [], maxChars = MAX_REPORT_CHARS }) {
  const head = [title, ...guardLines(guard), ...notes, failures.length ? `FAILURES: ${failures.length} distinct` : "FAILURES: none found"];
  const foot = ["NOT TESTED:", ...notTested.slice(0, 14).map((n) => clip(`- ${n}`, 200))];
  const body = [];
  let shown = 0;
  const size = (extra) => [...head, ...body, ...extra, ...foot].join("\n").length;
  for (const [index, failure] of failures.entries()) {
    const lines = failureLines(failure, index);
    if (shown >= MAX_FAILURES_SHOWN || size(lines) > maxChars - 200) break;
    body.push(...lines);
    shown += 1;
  }
  if (shown < failures.length) {
    const rest = failures.slice(shown).map((f) => f.check);
    body.push(clip(`+${rest.length} more (full list in the .json beside this report): ${[...new Set(rest)].join(", ")}`, 190));
  }
  return [...head, ...body, ...foot].join("\n").slice(0, maxChars - 1) + "\n";
}
