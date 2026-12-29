// The phases of one run. Each starts from a fresh copy of the app and records what it could not do.
import { openSession, setNetwork, settle, visit } from "./browser.mjs";
import { runAxe, runChecks, runFlow } from "./checks.mjs";
import { SHAPES, reshape } from "./data.mjs";
import { walk } from "./walk.mjs";

export const PHASES = ["routes", "flows", "network", "data", "narrow", "walk"];
const VIEWPORTS = [["320px", { width: 320, height: 640 }], ["zoom-200", { width: 640, height: 400, scale: 2 }]];
const WALKS = 4;

async function withSession(run, phase, options, body) {
  const session = await openSession(run.browser, { baseUrl: run.app.url, phase, failures: run.failures, repro: run.repro, ...options });
  try {
    await body(session);
  } catch (error) {
    session.fail("could-not-finish", `${phase} stopped: ${error.message.split("\n")[0]}`);
  } finally {
    await session.context.close();
  }
}

const routesOf = (project) => project.routes || ["/"];

async function sidewaysScroll(session) {
  const wrong = await session.page.evaluate(() => {
    const width = document.documentElement.clientWidth;
    if (document.documentElement.scrollWidth <= width + 1) return "";
    const past = [...document.querySelectorAll("body *")].filter((n) => n.checkVisibility() && n.getBoundingClientRect().right > width + 1);
    const node = past.at(-1);
    const named = node ? `${node.tagName.toLowerCase()}${node.id ? `#${node.id}` : ""}.${[...node.classList].join(".")}` : "unknown element";
    return `page is ${document.documentElement.scrollWidth}px wide in a ${width}px window (${named})`;
  });
  if (wrong) session.fail("sideways-scroll", wrong);
}

async function routes(run) {
  for (const route of routesOf(run.project)) {
    await withSession(run, `routes:${route}`, {}, async (s) => {
      await visit(s, route);
      await runChecks(s, run.project);
      await runAxe(s, run.project.expected.axeImpacts || ["serious", "critical"]);
    });
  }
}

async function flows(run) {
  for (const flow of run.project.flows || []) {
    await run.app.fresh();
    await withSession(run, `flows:${flow.id}`, {}, async (s) => {
      await runFlow(s, run.project, flow);
      await runChecks(s, run.project);
    });
  }
}

async function network(run) {
  for (const route of routesOf(run.project)) {
    for (const profile of ["offline", "slow", "500", "401"]) {
      await withSession(run, `network:${profile} ${route}`, {}, async (s) => {
        await setNetwork(s, profile, run.project.api || []);
        await visit(s, route);
        await runChecks(s, run.project);
        const text = (await s.page.locator("body").innerText()).trim();
        if (text.length < 20) s.fail("blank-page", `nothing to read on ${route} when the data request is ${profile}`);
      });
    }
  }
}

async function oneShape(run, shape, options) {
  const spec = run.project.data;
  await withSession(run, `data:${shape} ${options.width || 1280}px`, options, async (s) => {
    await s.context.route(spec.url, async (route) => {
      const response = await route.fetch();
      await route.fulfill({ response, json: reshape(await response.json(), shape, spec, run.naughty) });
    });
    const started = Date.now();
    await visit(s, spec.route || (run.project.pages && run.project.pages[0]) || "/");
    const seconds = (Date.now() - started) / 1000;
    const limit = run.project.expected.maxLoadSeconds;
    if (limit && seconds > limit) s.fail("slow-render", `${shape} data took over ${limit}s to show`);
    await runChecks(s, run.project);
    await sidewaysScroll(s);
    const first = spec.row && s.page.locator(spec.row).first();
    if (first && await first.isVisible()) {
      s.trail.push(`open first row (${shape} data)`);
      await first.click();
      await settle(s);
      await runChecks(s, run.project);
      await sidewaysScroll(s);
    }
    if (await s.page.evaluate(() => window.__stressXss === 1)) s.fail("injection", `text from the data ran as code (${shape} data)`);
  });
}

async function data(run) {
  if (!run.project.data) return void run.notTested.push("data extremes: the project file names no data endpoint");
  for (const shape of SHAPES) await oneShape(run, shape, {});
  for (const shape of ["long", "naughty"]) await oneShape(run, shape, VIEWPORTS[0][1]);
}

async function narrow(run) {
  for (const [name, size] of VIEWPORTS) {
    for (const route of routesOf(run.project)) {
      await withSession(run, `narrow:${name} ${route}`, size, async (s) => {
        await visit(s, route);
        await runChecks(s, run.project);
        await sidewaysScroll(s);
        const row = run.project.data?.row && s.page.locator(run.project.data.row).first();
        if (route === "/" && row && await row.isVisible()) {
          s.trail.push("open first row");
          await row.click();
          await settle(s);
          await sidewaysScroll(s);
        }
      });
    }
  }
}

async function randomWalk(run) {
  if (!run.app.resettable && !run.mutateOk) {
    return void run.notTested.push("random walk: it changes data; give --app for a throwaway copy, or --mutate-ok");
  }
  await run.app.fresh();
  let missed = 0;
  for (let n = 0; n < WALKS; n++) {
    await withSession(run, `walk:${n}`, {}, async (s) => {
      missed += await walk(s, run.project, { seed: run.seed * 100 + n, steps: Math.ceil(run.steps / WALKS), naughty: run.naughty });
    });
  }
  run.notes.push(`Random walk: ${Math.ceil(run.steps / WALKS) * WALKS} steps in ${WALKS} walks, ${missed} could not be performed.`);
}

const RUNNERS = { routes, flows, network, data, narrow, walk: randomWalk };

export async function runPhases(run, only) {
  for (const name of only ? [only] : PHASES) {
    if (!RUNNERS[name]) throw new Error(`unknown phase ${name}; phases: ${PHASES.join(", ")}`);
    if (name !== "flows" && name !== "walk") await run.app.fresh();
    if (name === "flows" && !run.app.resettable && !run.mutateOk) {
      run.notTested.push("flows: they change data; give --app for a throwaway copy, or --mutate-ok");
      continue;
    }
    const started = Date.now();
    await RUNNERS[name](run);
    process.stderr.write(`${name}: ${Math.round((Date.now() - started) / 1000)}s\n`);
  }
  if (only) run.notTested.push(`every phase except ${only} (--only)`);
}
