// Evaluates a project's invariants: "checks" hold on every screen; "flows" are short do-then-expect scripts.
import { createRequire } from "node:module";
import { setTimeout as sleep } from "node:timers/promises";
import { setNetwork, settle, visit } from "./browser.mjs";

const AXE = createRequire(import.meta.url).resolve("axe-core/axe.min.js");

const applies = (check, pathname) => !check.on || new RegExp(check.on).test(pathname);

// check.js is "E => ''" when fine, or a message saying what is wrong; E is the project's expected values.
export async function runChecks(session, project) {
  const { page } = session;
  let pathname;
  try {
    pathname = new URL(page.url()).pathname;
  } catch {
    return;
  }
  for (const check of project.checks || []) {
    if (!applies(check, pathname)) continue;
    try {
      const wrong = await page.evaluate(`(${check.js})(${JSON.stringify(project.expected)})`);
      if (wrong) session.fail(check.id, `${check.rule}: ${wrong}`);
    } catch (error) {
      if (!/context was destroyed|navigation/i.test(error.message)) session.fail(check.id, `check itself crashed: ${error.message}`);
    }
  }
}

export async function runAxe(session, impacts) {
  await session.page.addScriptTag({ path: AXE });
  const scan = session.page.evaluate(async (wanted) => {
    const result = await window.axe.run(document, { resultTypes: ["violations"] });
    return result.violations.filter((v) => wanted.includes(v.impact))
      .map((v) => `${v.id} (${v.impact}) ${v.help}; ${v.nodes.length} element(s), e.g. ${v.nodes[0].target.join(" ")}`);
  }, impacts);
  // axe waits on timers, and the page clock is paused: move it until the scan is done.
  let done = false;
  scan.finally(() => { done = true; }).catch(() => {});
  for (let i = 0; i < 600 && !done; i++) {
    await session.page.clock.runFor(50);
    await sleep(20);
  }
  const found = await scan;
  for (const message of found) session.fail(`axe:${message.split(" ")[0]}`, message);
}

const resolve = (value, project, saved) => {
  if (typeof value !== "string") return value;
  if (value.startsWith("$expected.")) return project.expected[value.slice(10)];
  return value.replace(/\$([a-z]\w*)/gi, (whole, name) => (name in saved ? saved[name] : whole));
};

const readNumber = async (page, selector) => {
  const text = await page.locator(selector).first().textContent();
  const digits = text.replace(/,/g, "").match(/\d+/);
  if (!digits) throw new Error(`no number in ${selector}: "${text}"`);
  return Number(digits[0]);
};

async function expectation(page, step, project, saved) {
  const target = page.locator(step.expect);
  if ("visible" in step) return (await target.first().isVisible()) === step.visible ? "" : `${step.expect} ${step.visible ? "is not" : "is"} visible`;
  if ("count" in step) {
    const n = await target.count();
    return n === Number(resolve(step.count, project, saved)) ? "" : `${step.expect}: ${n} elements`;
  }
  if ("text" in step) {
    const want = String(resolve(step.text, project, saved));
    const got = (await target.first().isVisible()) ? await target.first().innerText() : "(not visible)";
    return got.toLowerCase().includes(want.toLowerCase()) ? "" : `${step.expect} should say "${want}", says "${got.slice(0, 80)}"`;
  }
  if ("number" in step) {
    const want = saved[step.number.of] + (step.number.plus || 0);
    const got = await readNumber(page, step.expect);
    return got === want ? "" : `${step.expect} should be ${want}, is ${got}`;
  }
  if ("value" in step) {
    const got = await target.first().inputValue();
    return got === String(step.value) ? "" : `${step.expect} should hold "${step.value}", holds "${got.slice(0, 80)}"`;
  }
  if ("disabled" in step) return (await target.first().isDisabled()) === step.disabled ? "" : `${step.expect} disabled is ${!step.disabled}`;
  throw new Error(`unknown expectation: ${JSON.stringify(step)}`);
}

const STEPS = {
  goto: (s, step) => visit(s, step.goto),
  press: (s, step) => s.page.keyboard.press(step.press),
  click: (s, step) => s.page.locator(step.click).first().click(),
  fill: (s, step, project, saved) => s.page.locator(step.fill).first().fill(String(resolve(step.value, project, saved))),
  reload: (s) => s.page.reload(),
  net: (s, step, project) => setNetwork(s, step.net, step.url ? [step.url] : project.api),
  advance: (s, step) => s.page.clock.runFor(step.advance),
  // start a load without waiting for it, to look at the in-between state
  open: (s, step) => s.page.goto(step.open, { waitUntil: "domcontentloaded" }),
  read: async (s, step, project, saved) => { saved[step.as] = await readNumber(s.page, step.read); },
  readText: async (s, step, project, saved) => { saved[step.as] = (await s.page.locator(step.readText).first().innerText()).trim(); },
};

// Returns when the flow ends, or at its first broken expectation.
export async function runFlow(session, project, flow) {
  const saved = {};
  for (const step of flow.steps) {
    const kind = step.expect ? "expect" : Object.keys(step).find((k) => k in STEPS);
    session.trail.push(`${kind} ${JSON.stringify(step[kind]).slice(0, 60)}`);
    if (process.env.STRESS_TRACE) process.stderr.write(`${flow.id}: ${session.trail.at(-1)}\n`);
    try {
      if (kind === "expect") {
        const wrong = await expectation(session.page, step, project, saved);
        if (wrong) return session.fail(flow.id, `${flow.rule}: ${wrong}`);
      } else {
        await STEPS[kind](session, step, project, saved);
        if (!["open", "goto", "net", "advance"].includes(kind)) await settle(session);
      }
    } catch (error) {
      return session.fail(flow.id, `${flow.rule}: could not ${kind} ${step[kind]} (${error.message.split("\n")[0]})`);
    }
  }
}
