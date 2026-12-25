// Seeded random walk: click, type, press keys, go back, reload; check the invariants after every step.
import { settle, visit } from "./browser.mjs";
import { runChecks } from "./checks.mjs";
import { pick, prng } from "./pure.mjs";

const TARGETS = 'a[href], button, input, select, textarea, summary, label, [role="button"], [tabindex="0"], tr[data-id]';

// Numbers the visible, usable elements in page order and describes each.
function listTargets({ selector, skip }) {
  for (const old of document.querySelectorAll("[data-stress-i]")) old.removeAttribute("data-stress-i");
  const usable = [...document.querySelectorAll(selector)].filter((node) => {
    if (skip && node.matches(skip)) return false;
    if (node.disabled || node.type === "file" || !node.checkVisibility()) return false;
    const href = node.getAttribute("href");
    return !href || href.startsWith("/") || href.startsWith("#");
  }).slice(0, 80);
  return usable.map((node, i) => {
    node.setAttribute("data-stress-i", String(i));
    const typed = node.matches("textarea, input:not([type=checkbox]):not([type=radio]):not([type=submit]):not([type=button])");
    const name = (node.getAttribute("aria-label") || node.textContent || node.id || node.name || node.type || "").trim().replace(/\s+/g, " ");
    return { i, kind: node.tagName === "SELECT" ? "select" : typed ? "type" : "click", number: node.type === "number", name: `${node.tagName.toLowerCase()} "${name.slice(0, 30)}"` };
  });
}

async function act(session, rand, target, naughty) {
  const node = session.page.locator(`[data-stress-i="${target.i}"]`);
  const timeout = 1000;
  if (target.kind === "select") {
    const values = await node.evaluate((s) => [...s.options].filter((o) => !o.hidden && !o.disabled).map((o) => o.value));
    const value = pick(rand, values);
    session.trail.push(`choose ${JSON.stringify(value)} in ${target.name}`);
    await node.selectOption(value, { timeout });
  } else if (target.kind === "type") {
    const value = target.number ? pick(rand, ["0", "-5", "999999999", "1.5"]) : pick(rand, naughty);
    session.trail.push(`type ${JSON.stringify(value).slice(0, 40)} into ${target.name}`);
    await node.fill(value, { timeout });
  } else {
    session.trail.push(`click ${target.name}`);
    await node.click({ timeout });
  }
}

async function step(session, rand, project, naughty) {
  const roll = rand();
  const { page } = session;
  const keys = project.walk?.keys || ["Enter", "Escape", "Tab"];
  if (roll < 0.04) {
    session.trail.push("back");
    await page.goBack();
  } else if (roll < 0.08) {
    session.trail.push("reload");
    await page.reload();
  } else if (roll < 0.3) {
    const key = pick(rand, keys);
    session.trail.push(`press ${key}`);
    await page.keyboard.press(key);
  } else {
    const targets = await page.evaluate(listTargets, { selector: TARGETS, skip: project.walk?.skip || "" });
    if (targets.length) await act(session, rand, pick(rand, targets), naughty);
  }
}

// Returns how many steps could not be performed (element covered or gone).
export async function walk(session, project, { seed, steps, naughty }) {
  const rand = prng(seed);
  let missed = 0;
  await visit(session, "/");
  for (let i = 0; i < steps; i++) {
    try {
      await step(session, rand, project, naughty);
      await settle(session);
      if (session.page.url() === "about:blank") await visit(session, "/");
      await runChecks(session, project);
    } catch (error) {
      missed += 1;
      if (/Target .*closed|crashed/i.test(error.message)) throw error;
    }
  }
  return missed;
}
