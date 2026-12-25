// One sealed browser page: no internet, a paused clock, and collectors for what goes wrong.
import { setTimeout as sleep } from "node:timers/promises";
import { chromium } from "playwright";

export const launch = () => chromium.launch({
  args: ["--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1, EXCLUDE localhost"],
});

const isLocal = (url) => /^(https?:\/\/(127\.0\.0\.1|localhost)[:/]|data:|blob:|about:)/.test(url);

function noonToday() {
  const d = new Date();
  d.setHours(12, 0, 0, 0);
  return d.getTime();
}

function collect(page, session) {
  const fail = (check, message) => session.fail(check, message);
  page.on("pageerror", (e) => fail("uncaught-exception", e.message));
  page.on("console", (m) => {
    // Failed loads are judged from the response itself; under a forced fault, logging it is fine.
    if (!session.faulted && m.type() === "error" && !m.text().startsWith("Failed to load resource")) fail("console-error", m.text());
  });
  page.on("dialog", (d) => { fail("unexpected-dialog", d.message()); d.dismiss().catch(() => {}); });
  page.on("request", (r) => session.pending.add(r));
  page.on("requestfinished", (r) => session.pending.delete(r));
  page.on("requestfailed", (r) => {
    session.pending.delete(r);
    const why = r.failure()?.errorText || "";
    if (!session.faulted && isLocal(r.url()) && !why.includes("ERR_ABORTED")) fail("request-failed", `${r.method()} ${path(r.url())}: ${why}`);
  });
  page.on("response", (r) => {
    if (!session.faulted && r.status() >= 400) fail("http-error", `${r.request().method()} ${path(r.url())} answered ${r.status()}`);
  });
}

const path = (url) => new URL(url).pathname;

// session.fail records a failure with the trail of actions that led to it.
export async function openSession(browser, { baseUrl, phase, failures, repro, width = 1280, height = 800, scale = 1 }) {
  const context = await browser.newContext({
    baseURL: baseUrl, viewport: { width, height }, deviceScaleFactor: scale, reducedMotion: "reduce", serviceWorkers: "block",
  });
  await context.route((url) => !isLocal(url.href), (route) => route.abort());
  const page = await context.newPage();
  context.on("page", (popup) => popup.close().catch(() => {}));
  const session = { context, page, phase, trail: [], pending: new Set(), faulted: false };
  session.fail = (check, message) => {
    const trail = session.trail.slice(-8).join(" > ");
    failures.push({ check, message, where: phase, repro: `${repro} --only ${phase.split(":")[0]}${trail ? ` ; last steps: ${trail}` : ""}` });
  };
  collect(page, session);
  page.setDefaultTimeout(3000);
  await page.clock.install({ time: noonToday() });
  await page.clock.pauseAt(noonToday() + 1000);
  return session;
}

async function networkIdle(session, limitMs = 20000) {
  const end = Date.now() + limitMs;
  let quiet = 0;
  while (quiet < 3 && Date.now() < end) {
    await sleep(15);
    quiet = session.pending.size ? 0 : quiet + 1;
  }
}

// The clock moves a fixed amount per step, so timers fire at the same step on every run.
export async function settle(session, ms = 300) {
  await networkIdle(session);
  await session.page.clock.runFor(ms);
  await networkIdle(session);
}

export async function visit(session, route) {
  session.trail.push(`open ${route}`);
  await session.page.goto(route, { waitUntil: "load", timeout: 30000 });
  await settle(session);
}

const NETWORK = {
  offline: (route) => route.abort("internetdisconnected"),
  500: (route) => route.fulfill({ status: 500, contentType: "application/json", body: '{"error":"stress: server error"}' }),
  401: (route) => route.fulfill({ status: 401, contentType: "application/json", body: '{"error":"stress: not signed in"}' }),
  slow: async (route) => { await sleep(2500); await route.continue().catch(() => {}); },
};

export async function setNetwork(session, profile, globs) {
  for (const glob of globs) await session.context.unroute(glob);
  session.faulted = profile !== "normal" && profile !== "slow";
  if (profile === "normal") return;
  if (!NETWORK[profile]) throw new Error(`unknown network profile: ${profile}`);
  for (const glob of globs) await session.context.route(glob, NETWORK[profile]);
}
