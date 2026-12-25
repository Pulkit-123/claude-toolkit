/* Bug button, part 2 of 2 and the only file an app includes: capture and the box on screen. */
(function (root) {
  "use strict";
  // One script tag is enough: the other file is fetched from beside this one, and calls made meanwhile are kept.
  function loadCore() {
    var self = root.document && root.document.currentScript;
    if (!self || !self.src) return root.console && root.console.error("Bug button: load bugbutton-core.js first");
    var calls = [], session = null;
    function later(name) { return function () { var args = arguments; if (session) return session[name].apply(null, args); calls.push([name, args]); }; }
    var handle = { log: later("log"), open: later("open"), destroy: later("destroy") };
    var pending = null;
    root.BugButton = { start: function (options) { pending = options; return handle; }, log: handle.log };
    var tag = root.document.createElement("script");
    tag.src = self.src.replace(/bugbutton\.js/, "bugbutton-core.js");
    tag.onload = function () {
      var real = init(root.BugButtonCore);
      if (!pending) return;
      session = real.start(pending);
      calls.forEach(function (c) { session[c[0]].apply(null, c[1]); });
    };
    tag.onerror = function () { root.console.error("Bug button: bugbutton-core.js is missing next to bugbutton.js"); };
    (root.document.head || root.document.documentElement).appendChild(tag);
  }
  var truncateUtf8, redactString, redactSecrets, makeId, isValidId, normalizePngBase64, capReport, capturePageSnapshot;
  var readQueue, tryWriteQueue, saveToQueue, statusTextForResult, uploadEntry, settleEntry, flushQueue, MAX_ACTIONS;
  var MAX_LOGS, MAX_LOG_LINE_BYTES;
  var activeSession = null;
  function formatLogArgs(args) {
    return Array.prototype.map.call(args, function (a) {
      if (typeof a === "string") return a;
      try { return JSON.stringify(a); } catch (_err) { return String(a); }
    }).join(" ");
  }
  var LIGHT = "--ink:#1a1a1a;--ink-2:#5c5c5c;--line:#e5e5e5;--line-ui:#8a8a8a;--surface:#fff;--ground:#f7f7f5;--accent:#1f6f5c;--on-accent:#fff";
  var DARK = "--ink:#f2f2f0;--ink-2:#b4b4b0;--line:#3a3a38;--line-ui:#8a8a8a;--surface:#1c1c1b;--ground:#2a2a28;--accent:#6fc2ab;--on-accent:#0d1f1a";
  function shadowStyles() {
    return ":host{all:initial;" + LIGHT + ";color-scheme:light dark;font-family:system-ui,-apple-system,sans-serif}" +
      "@media(prefers-color-scheme:dark){:host{" + DARK + "}}" +
      "button{box-sizing:border-box;min-height:44px;padding:0 12px;border:1px solid transparent;border-radius:8px;font:600 16px/24px system-ui,-apple-system,sans-serif;cursor:pointer}" +
      "button:hover{filter:brightness(1.08)}button:active{filter:brightness(.85)}button:disabled{opacity:.55;cursor:not-allowed}" +
      "button:focus-visible,textarea:focus-visible{outline:2px solid var(--accent);outline-offset:2px}" +
      // Small to look at (32px glyph), full size to touch (48px).
      ".bb-btn{position:fixed;right:calc(env(safe-area-inset-right,0px) + 4px);bottom:calc(env(safe-area-inset-bottom,0px) + 4px);z-index:2147483647;width:48px;height:48px;padding:8px;border:0;border-radius:24px;background:transparent;color:#fff;opacity:.75}" +
      ".bb-btn:hover,.bb-btn:focus-visible{opacity:1}.bb-btn svg{display:block;width:32px;height:32px;box-sizing:border-box;padding:6px;border-radius:16px;background:#1f6f5c;box-shadow:0 0 0 1px rgba(255,255,255,.7)}" +
      ".bb-toast{position:fixed;right:16px;bottom:80px;max-width:calc(100vw - 64px);margin:0;padding:8px 12px;border-radius:8px;background:var(--ink);color:var(--surface);font:400 14px/20px system-ui,sans-serif;z-index:2147483647}.bb-toast[hidden]{display:none}" +
      "dialog{box-sizing:border-box;width:min(calc(100vw - 32px),420px);border:1px solid var(--line);border-radius:12px;padding:24px;background:var(--surface);color:var(--ink);box-shadow:0 8px 32px rgba(0,0,0,.16)}" +
      "dialog::backdrop{background:rgba(0,0,0,.4)}h2{margin:0 0 8px;font:600 20px/28px system-ui,sans-serif}" +
      ".bb-privacy,.bb-status,label{margin:0 0 12px;font-size:14px;line-height:20px}.bb-privacy{color:var(--ink-2)}label{display:block;margin-bottom:4px}" +
      ".bb-status{padding:8px 12px;border-radius:8px;background:var(--ground)}" +
      "textarea{width:100%;box-sizing:border-box;min-height:96px;padding:8px 12px;border:1px solid var(--line-ui);border-radius:8px;font:400 16px/24px system-ui,sans-serif;background:var(--surface);color:var(--ink);resize:vertical}" +
      ".bb-actions{display:flex;gap:8px;justify-content:flex-end;align-items:center;margin-top:16px;flex-wrap:wrap}" +
      ".bb-primary{background:var(--accent);color:var(--on-accent)}.bb-text{background:transparent;color:var(--ink)}" +
      "summary{min-height:44px;font-size:14px;line-height:44px;cursor:pointer}.bb-row{display:flex;gap:8px;align-items:center;justify-content:space-between;font-size:14px;line-height:20px;overflow-wrap:anywhere}";
  }
  function makeEl(doc, tag, cls, text) {
    var el = doc.createElement(tag);
    if (cls) el.className = cls;
    if (text) el.textContent = text;
    return el;
  }
  var BUG_PATH = "M9 9a3 3 0 0 1 6 0M8 10h8v5a4 4 0 0 1-8 0zM12 10v9M8 12 4 10M8 15H4M9 18l-4 3M16 12l4-2M16 15h4M15 18l4 3";
  function addBugIcon(doc, button) {
    if (!doc.createElementNS) return;
    var ns = "http://www.w3.org/2000/svg", svg = doc.createElementNS(ns, "svg"), path = doc.createElementNS(ns, "path");
    var attrs = { viewBox: "0 0 24 24", fill: "none", stroke: "currentColor", "stroke-width": "2", "stroke-linecap": "round", "stroke-linejoin": "round", "aria-hidden": "true" };
    Object.keys(attrs).forEach(function (name) { svg.setAttribute(name, attrs[name]); });
    path.setAttribute("d", BUG_PATH); svg.appendChild(path); button.appendChild(svg);
  }
  // On touch screens focusing the note box raises the keyboard over Send, so focus the dialog instead.
  function focusOnOpen(ui) {
    var touch = !!(root.matchMedia && root.matchMedia("(pointer: coarse)").matches);
    if (!touch) return ui.noteBox.focus();
    ui.dialog.tabIndex = -1;
    if (ui.dialog.focus) ui.dialog.focus();
  }
  // Share zips the copy in the app's own store, which exists only when the app's 127.0.0.1 server saved it.
  function canShareFrom(loc, endpoint) {
    var elsewhere = /^https?:\/\/(?!127\.0\.0\.1[:\/])/i.test(endpoint);
    return !!loc && loc.protocol === "http:" && loc.hostname === "127.0.0.1" && !!endpoint && !elsewhere;
  }
  function buildUi(doc, holds, canSend, canShare) {
    var host = makeEl(doc, "div"); host.setAttribute("data-bugbutton-host", "");
    var shadow = host.attachShadow({ mode: "open" });
    shadow.appendChild(makeEl(doc, "style", "", shadowStyles()));
    var trigger = makeEl(doc, "button", "bb-btn"); trigger.type = "button"; trigger.setAttribute("part", "button");
    trigger.setAttribute("aria-label", "Report bug"); trigger.title = "Report bug"; addBugIcon(doc, trigger);
    var dialog = makeEl(doc, "dialog"); dialog.setAttribute("aria-label", "Report bug");
    var status = makeEl(doc, "p", "bb-status", "");
    status.setAttribute("role", "status"); status.setAttribute("aria-live", "polite");
    var noteBox = makeEl(doc, "textarea"); noteBox.id = "bb-note";
    var label = makeEl(doc, "label", "", "What went wrong? (optional)"); label.setAttribute("for", "bb-note");
    var row = makeEl(doc, "div", "bb-actions"), bridge = !!(root.BugBridge && typeof root.BugBridge.share === "function");
    function add(wanted, cls, text) {
      if (!wanted) return null;
      var button = makeEl(doc, "button", cls, text); button.type = "button"; row.appendChild(button);
      return button;
    }
    // Only offer what works here: with no address there is nothing to send to.
    var shareBtn = add(bridge && canShare, "bb-text", "Share");
    var downloadBtn = add(!bridge, "bb-text", "Download reports");
    var closeBtn = add(true, "bb-text", "Close");
    var copyBtn = add(bridge || !canSend, canSend ? "bb-text" : "bb-primary", "Copy report");
    var saveBtn = add(canSend, "bb-primary", "Send report");
    var copyBox = makeEl(doc, "textarea"); copyBox.readOnly = true; copyBox.hidden = true; copyBox.setAttribute("aria-label", "Report text to copy");
    var saved = makeEl(doc, "details"), savedTitle = makeEl(doc, "summary", "", "Saved reports");
    var savedList = makeEl(doc, "div"), deleteAll = makeEl(doc, "button", "bb-text", "Delete all"); deleteAll.type = "button";
    saved.appendChild(savedTitle); saved.appendChild(savedList); saved.appendChild(deleteAll);
    dialog.appendChild(makeEl(doc, "h2", "", "Report bug"));
    dialog.appendChild(makeEl(doc, "p", "bb-privacy", holds));
    dialog.appendChild(status); dialog.appendChild(label); dialog.appendChild(noteBox); dialog.appendChild(row); dialog.appendChild(copyBox); dialog.appendChild(saved);
    var toast = makeEl(doc, "p", "bb-toast", ""); toast.setAttribute("role", "status"); toast.hidden = true;
    shadow.appendChild(trigger); shadow.appendChild(dialog); shadow.appendChild(toast); doc.body.appendChild(host);
    return { host: host, trigger: trigger, dialog: dialog, status: status, noteBox: noteBox, saveBtn: saveBtn, closeBtn: closeBtn, shareBtn: shareBtn, downloadBtn: downloadBtn,
      copyBtn: copyBtn, copyBox: copyBox, savedTitle: savedTitle, savedList: savedList, deleteAll: deleteAll, toast: toast };
  }
  function installConsoleHooks(pushLog, cleanups) {
    if (!root.console) return;
    ["error", "warn"].forEach(function (level) {
      var orig = root.console[level];
      if (typeof orig !== "function") return;
      root.console[level] = function () { pushLog(level, formatLogArgs(arguments)); return orig.apply(root.console, arguments); };
      cleanups.push(function () { root.console[level] = orig; });
    });
  }
  function installErrorAndFetchHooks(endpoint, origFetch, pushLog, onOnline, cleanups) {
    function onError(ev) { pushLog("error", ev && ev.message ? ev.message : "Uncaught error"); }
    function onReject(ev) { var r = ev && ev.reason; pushLog("error", "Unhandled rejection: " + (r && r.message ? r.message : String(r))); }
    root.addEventListener("error", onError); root.addEventListener("unhandledrejection", onReject); root.addEventListener("online", onOnline);
    cleanups.push(function () { root.removeEventListener("error", onError); root.removeEventListener("unhandledrejection", onReject); root.removeEventListener("online", onOnline); });
    if (!origFetch) return;
    var wrapped = root.fetch = function (input) {
      var url = typeof input === "string" ? input : (input && input.url) || "";
      return origFetch.apply(root, arguments).then(
        function (res) { if (!res.ok && (!endpoint || url !== endpoint)) pushLog("fetch", "HTTP " + res.status + " " + url.split("?")[0]); return res; },
        function (err) { if (!endpoint || url !== endpoint) pushLog("fetch", "Failed " + url.split("?")[0] + ": " + String(err)); throw err; }
      );
    };
    cleanups.push(function () { if (root.fetch === wrapped) root.fetch = origFetch; });
  }
  function captureScreenshot(opts, errors) {
    function check(raw) {
      if (!raw) return null;
      var norm = normalizePngBase64(raw);
      if (!norm) errors.push("screenshot: invalid png base64");
      return norm;
    }
    if (root.BugBridge && typeof root.BugBridge.screenshot === "function") {
      try { return Promise.resolve(check(root.BugBridge.screenshot())); }
      catch (err) { errors.push("screenshot: " + String(err)); return Promise.resolve(null); }
    }
    if (typeof opts.screenshot !== "function") return Promise.resolve(null);
    return Promise.resolve().then(opts.screenshot).then(check, function (err) { errors.push("screenshot: " + String(err)); return null; });
  }
  function showToast(toast, msg) {
    toast.textContent = msg; toast.hidden = false;
    root.setTimeout(function () { if (toast.textContent === msg) toast.hidden = true; }, 3000);
  }
  function isPrivateScreen(opts, errors) {
    var hidden = false;
    try { hidden = typeof opts.isPrivate === "function" && !!opts.isPrivate(); }
    catch (err) { hidden = true; errors.push("isPrivate: " + String(err)); }
    if (hidden) errors.push("private screen: no picture or page copy taken");
    return hidden;
  }
  // Coarse on purpose: enough to reproduce a layout bug, not enough to tell one device from another.
  function coarseDevice() {
    var agent = (root.navigator && root.navigator.userAgent) || "", width = root.innerWidth || 0;
    var found = /(Edg|Firefox|Chrome|Safari)/.exec(agent);
    return { browser: found ? found[1] : "other", screen: width < 600 ? "small" : width < 1024 ? "medium" : "large" };
  }
  function capturePayload(opts, actions, logs) {
    var errors = [], state = null, page = null;
    try { if (typeof opts.getState === "function") state = opts.getState(); } catch (err) { errors.push("state: " + String(err)); }
    var hidden = isPrivateScreen(opts, errors);
    try { if (!hidden && (opts.pageCopy === true || opts.pageText === true)) page = capturePageSnapshot(root.document, opts.pageText === true); } catch (err) { errors.push("page: " + String(err)); }
    return (hidden || opts.picture !== true ? Promise.resolve(null) : captureScreenshot(opts, errors)).then(function (screenshot) {
      var entry = {
        report: capReport({
          id: makeId(), time: new Date().toISOString(), app: String(opts.app || "app"),
          version: String(opts.version || "0.0.0"), platform: "web", note: "", state: state, actions: actions, logs: logs,
          device: coarseDevice(),
          seed: null, capture_errors: errors,
        }),
      };
      if (screenshot) entry.screenshot = screenshot;
      if (page) entry.page = page;
      return entry;
    });
  }
  function updateQueuedNote(storage, key, targetId, note) {
    var list = readQueue(storage, key);
    for (var i = list.length - 1; i >= 0; i -= 1) {
      if (!list[i].report || list[i].report.id !== targetId) continue;
      list[i].report.note = note;
      list[i].report = capReport(list[i].report);
      tryWriteQueue(storage, key, list);
      return list[i];
    }
    return null;
  }
  function bindDialogEvents(ui, state, handlers, cleanups) {
    ui.trigger.addEventListener("click", handlers.open);
    if (ui.saveBtn) ui.saveBtn.addEventListener("click", handlers.save);
    if (ui.copyBtn) ui.copyBtn.addEventListener("click", handlers.copy);
    ui.noteBox.addEventListener("input", handlers.typed);
    twoPress(ui.deleteAll, "Delete all", handlers.removeAll);
    ui.closeBtn.addEventListener("click", function () { handlers.close(); });
    if (ui.downloadBtn) ui.downloadBtn.addEventListener("click", handlers.download);
    if (ui.shareBtn) ui.shareBtn.addEventListener("click", function () {
      if (!state.entry || !root.BugBridge || !isValidId(state.entry.report.id)) return;
      handlers.share(function (id) { try { root.BugBridge.share(id); } catch (_err) { ui.status.textContent = "Could not share"; } });
    });
    ui.dialog.addEventListener("cancel", function (ev) { ev.preventDefault(); handlers.close(); });
    ui.noteBox.addEventListener("keydown", function (ev) { if ((ev.ctrlKey || ev.metaKey) && ev.key === "Enter") { ev.preventDefault(); handlers.save(); } });
    function onKey(ev) { if (ev.ctrlKey && ev.shiftKey && (ev.key === "B" || ev.key === "b")) { ev.preventDefault(); handlers.open(); } }
    root.addEventListener("keydown", onKey);
    cleanups.push(function () { root.removeEventListener("keydown", onKey); });
  }
  function queueStatusText(q, endpoint) {
    if (!q || !q.saved) return "Could not save. Browser storage is full or blocked.";
    var text = endpoint ? "Not sent. Press Send report to send it." : "Cannot send from here. Copy or download it.";
    if (q.droppedScreenshot) text += " Oldest screenshots dropped to make room.";
    var waiting = q.queue.filter(function (it) { return !it.draft && !it.failed; }).length;
    var failed = q.queue.filter(function (it) { return it.failed; }).length;
    if (endpoint && waiting) text += " " + waiting + " sent earlier still waiting.";
    if (failed) text += " " + failed + " could not be sent and are kept here.";
    return text;
  }
  function isEmptyReport(entry, note) {
    var report = entry.report;
    return !note && !entry.screenshot && !entry.page && report.state === null && !report.actions.length && !report.logs.length;
  }
  // Deleting cannot be undone, so the same button has to be pressed twice.
  function twoPress(button, label, run) {
    button.addEventListener("click", function () {
      if (button.textContent === label) return void (button.textContent = "Press again to delete");
      button.textContent = label; run();
    });
  }
  function renderSaved(ctx, ui, remove) {
    var doc = root.document, list = readQueue(ctx.storage, ctx.queueKey);
    ui.savedTitle.textContent = "Saved reports (" + list.length + ")";
    ui.savedList.textContent = "";
    ui.deleteAll.textContent = "Delete all"; ui.deleteAll.hidden = !list.length;
    list.forEach(function (it) {
      var row = makeEl(doc, "div", "bb-row"), button = makeEl(doc, "button", "bb-text", "Delete"); button.type = "button";
      row.appendChild(makeEl(doc, "span", "", String(it.report.time || "").slice(11, 19) + " " + (it.report.note || "(no note)").slice(0, 40)));
      twoPress(button, "Delete", function () { remove(it.report.id); });
      row.appendChild(button); ui.savedList.appendChild(row);
    });
  }
  function removeReports(ctx, state, ui, closeDialog, id) {
    var list = id ? readQueue(ctx.storage, ctx.queueKey).filter(function (it) { return it.report.id !== id; }) : [];
    if (!tryWriteQueue(ctx.storage, ctx.queueKey, list)) return void (ui.status.textContent = "Could not delete");
    if (!id || (state.entry && state.entry.report.id === id)) { state.entry = null; return closeDialog(id ? "Report deleted" : "All reports deleted"); }
    ui.status.textContent = "Report deleted";
    renderSaved(ctx, ui, function (next) { removeReports(ctx, state, ui, closeDialog, next); });
  }
  function copyReport(ctx, state, ui) {
    if (!state.entry) return;
    keepTypedNote(ctx, state, ui);
    var text = JSON.stringify([state.entry]);
    var byHand = function () {
      ui.copyBox.value = text; ui.copyBox.hidden = false; ui.copyBox.select();
      ui.status.textContent = "Select all and copy the lower box. Not sent.";
    };
    if (!root.navigator || !root.navigator.clipboard) return byHand();
    root.navigator.clipboard.writeText(text).then(function () { ui.status.textContent = "Copied. Not sent."; }, byHand);
  }
  // Pressing Send is what turns a kept capture into something that may leave the device.
  function releaseDraft(ctx, state) {
    delete state.entry.draft;
    var list = readQueue(ctx.storage, ctx.queueKey);
    list.forEach(function (it) { if (it.report.id === state.entry.report.id) delete it.draft; });
    tryWriteQueue(ctx.storage, ctx.queueKey, list);
  }
  function downloadReports(ctx, ui) {
    var doc = root.document, list = readQueue(ctx.storage, ctx.queueKey);
    if (!list.length) return void (ui.status.textContent = "No reports to download");
    var url = root.URL.createObjectURL(new root.Blob([JSON.stringify(list)], { type: "application/json" }));
    var link = doc.createElement("a");
    link.href = url; link.download = "bug-reports-" + ctx.app + ".json";
    ui.dialog.appendChild(link); link.click(); ui.dialog.removeChild(link);
    root.setTimeout(function () { root.URL.revokeObjectURL(url); }, 1000);
    ui.status.textContent = "Download started: " + list.length + (list.length === 1 ? " report" : " reports");
  }
  function keepTypedNote(ctx, state, ui) {
    var note = ui.noteBox.value.trim();
    if (state.entry && note) {
      state.entry.report.note = redactString(note); // goes with the send even if storage refused the report
      state.entry = updateQueuedNote(ctx.storage, ctx.queueKey, state.entry.report.id, note) || state.entry;
    }
    return note;
  }
  function closeKeepingNote(ctx, state, ui, closeDialog) {
    keepTypedNote(ctx, state, ui);
    closeDialog(state.saved ? "Kept, not sent" : "Could not save");
  }
  function submitSavedReport(ctx, state, ui, closeDialog) {
    if (!ctx.endpoint || !ctx.origFetch) return; // no address: Ctrl+Enter has nothing to do
    if (!state.entry) return closeDialog("Could not save");
    if (ui.saveBtn.disabled) return;
    var targetId = state.entry.report.id;
    if (isEmptyReport(state.entry, ui.noteBox.value.trim())) return void (ui.status.textContent = "Nothing to send. Type what went wrong.");
    keepTypedNote(ctx, state, ui);
    releaseDraft(ctx, state);
    ui.saveBtn.disabled = true; ui.status.textContent = "Sending\u2026";
    uploadEntry(state.entry, ctx.endpoint, ctx.origFetch.bind(root)).then(function (res) {
      settleEntry(ctx.storage, ctx.queueKey, targetId, res);
      if (res.sent) ctx.retryQueued();
      var msg = res.sent || state.saved ? statusTextForResult(res) : "Not sent and not saved: " + res.reason + ".";
      // A newer report may be open by now: tell the person, but leave its box alone.
      if (state.entry && state.entry.report.id === targetId && state.open) closeDialog(msg); else ctx.toast(msg);
    });
  }
  function sendThenShare(ctx, state, ui, share) {
    var id = state.entry.report.id;
    if (isEmptyReport(state.entry, ui.noteBox.value.trim())) return void (ui.status.textContent = "Nothing to share. Type what went wrong.");
    keepTypedNote(ctx, state, ui);
    releaseDraft(ctx, state);
    ui.status.textContent = "Sending\u2026";
    uploadEntry(state.entry, ctx.endpoint, ctx.origFetch.bind(root)).then(function (res) {
      settleEntry(ctx.storage, ctx.queueKey, id, res);
      // Sharing is the way out when sending fails, so it happens either way.
      ui.status.textContent = statusTextForResult(res);
      share(id);
    });
  }
  function syncSend(state, ui) {
    if (ui.saveBtn) ui.saveBtn.disabled = !state.entry || isEmptyReport(state.entry, ui.noteBox.value.trim());
  }
  function makeHandlers(ctx, state, ui, closeDialog, openDialog) {
    return {
      open: openDialog,
      close: function () { closeKeepingNote(ctx, state, ui, closeDialog); },
      download: function () { keepTypedNote(ctx, state, ui); downloadReports(ctx, ui); },
      save: function () { submitSavedReport(ctx, state, ui, closeDialog); },
      share: function (done) { sendThenShare(ctx, state, ui, done); },
      copy: function () { copyReport(ctx, state, ui); },
      typed: function () { syncSend(state, ui); },
      removeAll: function () { removeReports(ctx, state, ui, closeDialog, null); },
    };
  }
  function getSafeStorage() { try { return root.localStorage || null; } catch (_err) { return null; } }
  function privacyText(opts) {
    var extra = opts.picture === true ? " and a picture of this screen" : "";
    if (opts.pageText === true) extra += " and the text on this page"; else if (opts.pageCopy === true) extra += " and the page layout";
    return "A report holds your note, app details, app state, recent steps and errors, browser type, screen size" + extra + ".";
  }
  function createSession(opts) {
    var endpoint = opts.endpoint ? String(opts.endpoint) : "", storage = getSafeStorage();
    var queueKey = "bugbutton_queue_" + String(opts.app || "app"),
      origFetch = typeof root.fetch === "function" ? root.fetch : null;
    var actions = [], logs = [], cleanups = [], state = { open: false, saved: false, entry: null, focusEl: null }, ui = buildUi(root.document, privacyText(opts), !!endpoint, canShareFrom(root.location, endpoint));
    var pushLog = function (lvl, text) {
      logs.push(truncateUtf8(new Date().toISOString() + " [" + lvl + "] " + redactString(text), MAX_LOG_LINE_BYTES));
      if (logs.length > MAX_LOGS) logs.shift();
    };
    var recordAction = function (name, detail) {
      actions.push({ t: new Date().toISOString(), name: String(name), detail: detail === undefined ? null : redactSecrets(detail) });
      if (actions.length > MAX_ACTIONS) actions.shift();
    };
    var retryQueued = function () {
      return endpoint && origFetch ? flushQueue({ storage: storage, key: queueKey, endpoint: endpoint, fetchFn: origFetch.bind(root) }) : Promise.resolve();
    };
    var closeDialog = function (msg) {
      if (!state.open) return;
      var focusEl = state.focusEl;
      if (msg) { ui.status.textContent = msg; showToast(ui.toast, msg); }
      if (ui.saveBtn) ui.saveBtn.disabled = false;
      try { if (ui.dialog.open && typeof ui.dialog.close === "function") ui.dialog.close(); } catch (_err) { /* ignore close error */ }
      state.open = false; ui.trigger.disabled = false;
      if (typeof opts.resume === "function") try { opts.resume(); } catch (_err) { pushLog("error", "resume failed"); }
      state.focusEl = null;
      if (focusEl && typeof focusEl.focus === "function") try { focusEl.focus(); } catch (_err) { /* detached */ }
    };
    var openDialog = function () {
      if (state.open) return;
      state.open = true; state.saved = false; state.entry = null; ui.trigger.disabled = true; if (ui.saveBtn) ui.saveBtn.disabled = false; state.focusEl = root.document.activeElement;
      if (typeof opts.pause === "function") try { opts.pause(); } catch (_err) { pushLog("error", "pause failed"); }
      var captured;
      try { captured = Promise.resolve(capturePayload(opts, actions, logs)); }
      catch (err) { captured = Promise.reject(err); }
      captured.then(function (entry) {
        entry.draft = true; state.entry = entry; ui.noteBox.value = ""; ui.copyBox.hidden = true;
        var q = saveToQueue(readQueue(storage, queueKey), entry, storage, queueKey);
        state.saved = q.saved;
        ui.status.textContent = queueStatusText(q, endpoint); syncSend(state, ui); renderSaved(ctx, ui, function (id) { removeReports(ctx, state, ui, closeDialog, id); });
        try {
          if (typeof ui.dialog.showModal === "function") ui.dialog.showModal();
          focusOnOpen(ui);
        } catch (_err) { closeDialog(q.saved ? ui.status.textContent : "Could not save"); }
      }).catch(function (err) {
        pushLog("error", "report failed: " + String(err));
        closeDialog("Could not save");
      });
    };
    var ctx = { storage: storage, queueKey: queueKey, endpoint: endpoint, origFetch: origFetch, retryQueued: retryQueued,
      app: String(opts.app || "app"), toast: function (msg) { showToast(ui.toast, msg); } };
    bindDialogEvents(ui, state, makeHandlers(ctx, state, ui, closeDialog, openDialog), cleanups);
    installConsoleHooks(pushLog, cleanups); installErrorAndFetchHooks(endpoint, origFetch, pushLog, retryQueued, cleanups);
    retryQueued(); return { log: recordAction, open: openDialog,
      destroy: function () {
        closeDialog();
        for (var i = cleanups.length - 1; i >= 0; i -= 1) cleanups[i]();
        if (ui.host.parentNode) ui.host.parentNode.removeChild(ui.host);
      },
    };
  }
  function init(C) {
    truncateUtf8 = C.truncateUtf8; redactString = C.redactString; redactSecrets = C.redactSecrets; makeId = C.makeId;
    isValidId = C.isValidId; normalizePngBase64 = C.normalizePngBase64; capReport = C.capReport; capturePageSnapshot = C.capturePageSnapshot;
    readQueue = C.readQueue; tryWriteQueue = C.tryWriteQueue; saveToQueue = C.saveToQueue; statusTextForResult = C.statusTextForResult;
    uploadEntry = C.uploadEntry; settleEntry = C.settleEntry; flushQueue = C.flushQueue; MAX_ACTIONS = C.MAX_ACTIONS;
    MAX_LOGS = C.MAX_LOGS; MAX_LOG_LINE_BYTES = C.MAX_LOG_LINE_BYTES;
  var BugButton = {
    start: function (options) { if (activeSession) activeSession.destroy(); activeSession = createSession(options || {}); return activeSession; },
    log: function (name, detail) { if (activeSession) activeSession.log(name, detail); },
  };
  root.BugButton = BugButton;
  if (typeof module !== "undefined" && module.exports) {
    module.exports = {
      canShareFrom: canShareFrom,
      BugButton: BugButton, isSecretKey: C.isSecretKey, redactString: C.redactString, redactSecrets: C.redactSecrets,
      byteLength: C.byteLength, truncateUtf8: C.truncateUtf8, makeId: C.makeId, isValidId: C.isValidId,
      normalizePngBase64: C.normalizePngBase64, capReport: C.capReport, scrubHtml: C.scrubHtml,
      saveToQueue: C.saveToQueue, statusTextForResult: C.statusTextForResult,
      buildReportFormData: C.buildReportFormData, uploadEntry: C.uploadEntry, flushQueue: C.flushQueue,
      MAX_ACTIONS: C.MAX_ACTIONS, MAX_LOGS: C.MAX_LOGS, MAX_LOG_LINE_BYTES: C.MAX_LOG_LINE_BYTES,
      MAX_STATE_BYTES: C.MAX_STATE_BYTES, MAX_REPORT_BYTES: C.MAX_REPORT_BYTES, MAX_QUEUE_ITEMS: C.MAX_QUEUE_ITEMS,
    };
  }
    return BugButton;
  }
  var core = root.BugButtonCore || (typeof module !== "undefined" && module.exports ? require("./bugbutton-core.js") : null);
  if (core) init(core); else loadCore();
})(typeof window !== "undefined" ? window : globalThis);
