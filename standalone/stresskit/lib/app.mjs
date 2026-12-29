// Runs the app under test from a throwaway copy of its folder, so every phase can start from the same data.
import { spawn } from "node:child_process";
import { cpSync, mkdtempSync, rmSync } from "node:fs";
import { createServer } from "node:net";
import { tmpdir } from "node:os";
import { basename, join } from "node:path";
import { setTimeout as sleep } from "node:timers/promises";

function portIsFree(port) {
  return new Promise((resolve) => {
    const probe = createServer().once("error", () => resolve(false));
    probe.listen(port, "127.0.0.1", () => probe.close(() => resolve(true)));
  });
}

async function waitFor(url, child, log) {
  for (let i = 0; i < 150; i++) {
    if (child.exitCode !== null) break;
    try {
      await fetch(url);
      return;
    } catch {
      await sleep(100);
    }
  }
  throw new Error(`the app did not answer at ${url}: ${log.join("").slice(-800)}`);
}

// start: argv from the project file, with {app}, {port} and {project} filled in.
export function appRunner({ start, appDir, port, projectDir, ready = "/" }) {
  const url = `http://127.0.0.1:${port}`;
  let child = null;
  let temp = null;

  function killGroup(pid, signal) {
    try {
      process.kill(-pid, signal); // the group this runner started, nothing else
    } catch (err) {
      if (err?.code !== "ESRCH") throw err;
    }
  }

  async function stop() {
    if (child && child.exitCode === null) {
      const pid = child.pid;
      const gone = new Promise((resolve) => child.once("exit", resolve));
      killGroup(pid, "SIGTERM");
      const timer = setTimeout(() => {
        if (child && child.exitCode === null) killGroup(pid, "SIGKILL");
      }, 3000);
      timer.unref?.();
      await gone;
      clearTimeout(timer);
    }
    child = null;
    if (temp) rmSync(temp, { recursive: true, force: true });
    temp = null;
  }

  // A killed or timed-out run must not leave the app running.
  const cleanUp = () => {
    if (child && child.exitCode === null) killGroup(child.pid, "SIGTERM");
    if (temp) rmSync(temp, { recursive: true, force: true });
  };
  for (const signal of ["SIGINT", "SIGTERM", "SIGALRM", "SIGHUP"]) process.once(signal, () => { cleanUp(); process.exit(130); });

  async function fresh() {
    await stop();
    if (!(await portIsFree(port))) throw new Error(`port ${port} is in use by another process; pick another with --port`);
    temp = mkdtempSync(join(tmpdir(), "stress-"));
    const copy = join(temp, basename(appDir));
    cpSync(appDir, copy, { recursive: true, filter: (p) => basename(p) !== ".git" });
    const argv = start.map((a) => a.replace("{app}", copy).replace("{port}", String(port)).replace("{project}", projectDir));
    const log = [];
    child = spawn(argv[0], argv.slice(1), { detached: true, stdio: ["ignore", "pipe", "pipe"] });
    for (const stream of [child.stdout, child.stderr]) stream.on("data", (d) => log.push(String(d)));
    await waitFor(url + ready, child, log);
  }

  return { url, fresh, stop, resettable: true };
}

export const externalApp = (url) => ({ url: url.replace(/\/$/, ""), fresh: async () => {}, stop: async () => {}, resettable: false });
