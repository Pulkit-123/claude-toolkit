// `stress run` and `stress approve`. Exit codes: 0 clean, 1 failures, 2 changed expected values, 3 could not run.
import { existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { createInterface } from "node:readline/promises";
import { fileURLToPath } from "node:url";
import { parseArgs } from "node:util";
import { appRunner, externalApp } from "./app.mjs";
import { launch } from "./browser.mjs";
import { PHASES, runPhases } from "./phases.mjs";
import { compareGuard, dedupe, guardEntries, renderReport } from "./pure.mjs";

const KIT = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const USAGE = `stress run --project DIR (--app APPDIR [--port N] | --url URL) [--seed N] [--steps N] [--only PHASE] [--mutate-ok] [--out FILE]
stress approve --project DIR      (a person, in a terminal)
phases: ${PHASES.join(", ")}`;

const OPTIONS = {
  project: { type: "string" }, app: { type: "string" }, url: { type: "string" }, port: { type: "string", default: "8791" },
  seed: { type: "string", default: "1" }, steps: { type: "string", default: "200" }, only: { type: "string" },
  out: { type: "string" }, "mutate-ok": { type: "boolean", default: false },
};

const readJson = (file) => JSON.parse(readFileSync(file, "utf8"));
const lockFile = (dir) => join(dir, "approved.lock.json");

export function loadProject(dir) {
  const file = join(dir, "invariants.json");
  if (!existsSync(file)) throw new Error(`no invariants.json in ${dir}`);
  const project = readJson(file);
  if (!project.expected) throw new Error(`${file} has no "expected" block`);
  const lock = existsSync(lockFile(dir)) ? readJson(lockFile(dir)) : null;
  return { project, guard: compareGuard(project, lock) };
}

async function approve(dir) {
  const { project, guard } = loadProject(dir);
  if (!process.stdin.isTTY) throw new Error("approve needs a person at a terminal; an agent must not approve expected values");
  console.log(JSON.stringify(project.expected, null, 2));
  console.log(guard.approved ? `changed: ${guard.changed}\nremoved: ${guard.removed}\nadded: ${guard.added}` : "nothing approved yet");
  const ask = createInterface({ input: process.stdin, output: process.stdout });
  const answer = await ask.question('Type "approve" to accept these expected values and checks: ');
  ask.close();
  if (answer.trim() !== "approve") return 1;
  writeFileSync(lockFile(dir), `${JSON.stringify(guardEntries(project), null, 2)}\n`);
  console.log(`wrote ${lockFile(dir)}`);
  return 0;
}

function makeApp(args, project, projectDir) {
  if (args.url) return externalApp(args.url);
  if (!args.app || !project.app?.start) throw new Error("give --url, or --app with app.start in invariants.json");
  return appRunner({ start: project.app.start, ready: project.app.ready, appDir: resolve(args.app), port: Number(args.port), projectDir });
}

const NEVER_TESTED = [
  "load and many users at once; server-side fuzzing of the API",
  "other browsers than Chromium, real phones, screen readers, dark theme",
  "whether the data itself is right, beyond the checks in invariants.json",
  "anything that needs the internet (blocked on purpose)",
];

async function run(args, projectDir) {
  const { project, guard } = loadProject(projectDir);
  const seed = Number(args.seed);
  const steps = Number(args.steps);
  if (!Number.isInteger(seed) || !Number.isInteger(steps) || steps < 1) throw new Error("--seed and --steps must be whole numbers");
  const out = resolve(args.out || join(projectDir, "reports", `seed-${seed}.txt`));
  const target = args.url ? `--url ${args.url}` : `--app ${args.app} --port ${args.port}`;
  const state = {
    project, seed, steps, mutateOk: args["mutate-ok"], failures: [], notes: [], notTested: [],
    naughty: readJson(join(KIT, "fixtures", "naughty.json")),
    repro: `stress run --project ${args.project} ${target} --seed ${seed}`,
    app: makeApp(args, project, projectDir),
  };
  const started = Date.now();
  try {
    state.browser = await launch();
    await runPhases(state, args.only);
  } finally {
    await state.browser?.close();
    await state.app.stop();
  }
  const failures = dedupe(state.failures);
  const report = renderReport({
    title: `stresskit: ${project.name || "project"}, seed ${seed}`, guard, failures, notes: state.notes,
    notTested: [...state.notTested, ...(project.notTested || []), ...NEVER_TESTED],
  });
  mkdirSync(dirname(out), { recursive: true });
  writeFileSync(out, report);
  writeFileSync(out.replace(/\.txt$/, "") + ".json", JSON.stringify(failures, null, 1));
  process.stdout.write(report);
  process.stderr.write(`report: ${out} (${report.length} characters, ${Math.round((Date.now() - started) / 1000)}s)\n`);
  if (!guard.ok) return 2;
  return failures.length ? 1 : 0;
}

export async function main(argv) {
  try {
    const { values, positionals } = parseArgs({ args: argv, options: OPTIONS, allowPositionals: true });
    const [command] = positionals;
    if (!["run", "approve"].includes(command) || !values.project) {
      console.log(USAGE);
      return 3;
    }
    const projectDir = resolve(values.project);
    return command === "approve" ? await approve(projectDir) : await run(values, projectDir);
  } catch (error) {
    console.error(`stress: ${error.message}`);
    return 3;
  }
}
