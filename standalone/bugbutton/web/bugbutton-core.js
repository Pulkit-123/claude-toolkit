/* Bug button, part 1 of 2: privacy rules, size caps, storage and sending. Loaded by bugbutton.js. */
(function (root) {
  "use strict";
  var SECRET_KEY_RE = /key|token|secret|password|cookie|authorization/i;
  var SECRET_STRING_RULES = [
    [/(\b[a-z][a-z0-9+.-]{0,30}:\/\/)[^\s\/@"']{1,200}:[^\s\/@"']{1,200}@/gi, "$1[removed]@"],
    [/\b(bearer)\s+[A-Za-z0-9._~+/=-]+/gi, "$1 [removed]"],
    [/\b(basic)\s+[A-Za-z0-9+/=]{8,}/gi, "$1 [removed]"],
    [/("(?:[^"]*(?:key|token|secret|password|cookie|authorization)[^"]*)"\s*:\s*)(?:"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*')/gi, '$1"[removed]"'],
    [/\b(authorization|set-cookie|cookie)(\s*[:=]\s*)[^\r\n]+/gi, "$1$2[removed]"],
    [/(\b[A-Za-z0-9_.-]*(?:key|token|secret|password|cookie|authorization)[A-Za-z0-9_.-]*\s*[:=]\s*)(?!\[removed\](?:$|[\s&,;"'\]}]))(?:"[^"]*"|'[^']*'|[^\s&,;"'\]}]+)/gi, "$1[removed]"],
    [/\b(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|sk-(?:proj-|ant-|live-|test-)?[A-Za-z0-9_-]{16,}|AKIA[0-9A-Z]{16}|xox[baprs]-[A-Za-z0-9-]{10,}|AIza[0-9A-Za-z_-]{20,}|eyJ[A-Za-z0-9_-]{8,}\.eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,})\b/g, "[removed]"],
    [/[A-Za-z0-9._%+-]{1,64}@[A-Za-z0-9-]{1,63}(?:\.[A-Za-z0-9-]{1,63}){1,4}/g, "[removed]"],
    [/(^|[^\w.:-])\+?\d(?:[ -]?\d){9,14}(?![\w.:-])/g, "$1[removed]"],
    [/\/(?:Users|home)\/[^\/\s"']{1,100}/g, "~"],
  ];
  var ID_RE = /^\d{8}-\d{6}-[a-z0-9]{4}$/; var SUFFIX_RE = /^[a-z0-9]{4}$/i; var PNG_B64_PREFIX = "iVBORw0KGgo"; var B64_RE = /^[A-Za-z0-9+/=]+$/;
  var MAX_ACTIONS = 20, MAX_LOGS = 30, MAX_LOG_LINE_BYTES = 2048;
  var MAX_STATE_BYTES = 204800, MAX_REPORT_BYTES = 1048576, MAX_QUEUE_ITEMS = 10;
  function byteLength(str) {
    var s = String(str);
    if (typeof TextEncoder !== "undefined") return new TextEncoder().encode(s).length;
    return encodeURIComponent(s).replace(/%[A-F\d]{2}/gi, "x").length;
  }
  function truncateUtf8(str, maxBytes) {
    var s = String(str);
    if (byteLength(s) <= maxBytes) return s;
    var lo = 0, hi = s.length;
    while (lo < hi) {
      var mid = (lo + hi + 1) >> 1;
      if (byteLength(s.slice(0, mid)) <= maxBytes) lo = mid; else hi = mid - 1;
    }
    return s.slice(0, lo);
  }
  function isSecretKey(key) { return SECRET_KEY_RE.test(String(key)); }
  function redactString(text) {
    var out = String(text);
    for (var i = 0; i < SECRET_STRING_RULES.length; i += 1) {
      out = out.replace(SECRET_STRING_RULES[i][0], SECRET_STRING_RULES[i][1]);
    }
    return out;
  }
  function redactSecrets(value, seen) {
    if (typeof value === "string") return redactString(value);
    if (value === null || typeof value !== "object") return value;
    var visited = seen || new WeakSet();
    if (visited.has(value)) return "[circular]";
    visited.add(value);
    var out = Array.isArray(value) ? value.map(function (item) { return redactSecrets(item, visited); }) : {};
    if (!Array.isArray(value)) {
      Object.keys(value).forEach(function (k) { out[k] = isSecretKey(k) ? "[removed]" : redactSecrets(value[k], visited); });
    }
    visited.delete(value);
    return out;
  }
  function randomHex4() {
    if (typeof crypto !== "undefined" && crypto.getRandomValues) {
      var buf = new Uint8Array(2);
      crypto.getRandomValues(buf);
      return buf[0].toString(16).padStart(2, "0") + buf[1].toString(16).padStart(2, "0");
    }
    return Math.floor(Math.random() * 0x10000).toString(16).padStart(4, "0");
  }
  function pad2(n) { return n < 10 ? "0" + n : String(n); }
  function makeId(date, hex4) {
    var d = date || new Date();
    var suffix;
    if (hex4 === undefined || hex4 === null) {
      suffix = randomHex4();
    } else if (typeof hex4 === "string" && SUFFIX_RE.test(hex4)) {
      suffix = hex4.toLowerCase();
    } else {
      throw new Error("Invalid id suffix");
    }
    var day = String(d.getUTCFullYear()) + pad2(d.getUTCMonth() + 1) + pad2(d.getUTCDate());
    var hms = pad2(d.getUTCHours()) + pad2(d.getUTCMinutes()) + pad2(d.getUTCSeconds());
    return day + "-" + hms + "-" + suffix;
  }
  function isValidId(id) { return typeof id === "string" && ID_RE.test(id); }
  function normalizePngBase64(input) {
    if (typeof input !== "string" || !input.trim()) return null;
    var s = input.trim(), prefix = "data:image/png;base64,";
    if (s.toLowerCase().indexOf(prefix) === 0) s = s.slice(prefix.length);
    s = s.replace(/\s+/g, "");
    return s.startsWith(PNG_B64_PREFIX) && s.length % 4 === 0 && B64_RE.test(s) ? s : null;
  }
  function markTruncated(list, name) { if (list.indexOf(name) === -1) list.push(name); }
  function capLogs(logs, truncated) {
    var arr = Array.isArray(logs) ? logs.slice() : [];
    if (arr.length > MAX_LOGS) { arr = arr.slice(arr.length - MAX_LOGS); markTruncated(truncated, "logs"); }
    return arr.map(function (line) {
      var text = typeof line === "string" ? line : JSON.stringify(line);
      if (byteLength(text) <= MAX_LOG_LINE_BYTES) return text;
      markTruncated(truncated, "logs");
      return truncateUtf8(text, MAX_LOG_LINE_BYTES);
    });
  }
  function capState(state, truncated) {
    var redacted = redactSecrets(state), json;
    try { json = JSON.stringify(redacted); }
    catch (_err) { markTruncated(truncated, "state"); return { _truncated: true, reason: "unserializable" }; }
    if (json === undefined || byteLength(json) <= MAX_STATE_BYTES) return redacted;
    markTruncated(truncated, "state");
    return { _truncated: true, preview: truncateUtf8(json, MAX_STATE_BYTES - 64) };
  }
  function shrinkReport(report, truncated) {
    function size() { return byteLength(JSON.stringify(report)); }
    while (size() > MAX_REPORT_BYTES && report.logs.length > 0) {
      report.logs.shift(); markTruncated(truncated, "logs"); markTruncated(truncated, "report");
    }
    while (size() > MAX_REPORT_BYTES && report.actions.length > 0) {
      report.actions.shift(); markTruncated(truncated, "actions"); markTruncated(truncated, "report");
    }
    if (size() > MAX_REPORT_BYTES && report.state !== null) {
      report.state = { _truncated: true }; markTruncated(truncated, "state"); markTruncated(truncated, "report");
    }
    if (size() > MAX_REPORT_BYTES && report.note) {
      report.note = truncateUtf8(report.note, 2048); markTruncated(truncated, "note"); markTruncated(truncated, "report");
    }
    return report;
  }
  function capReport(raw) {
    var truncated = Array.isArray(raw.truncated) ? raw.truncated.slice() : [];
    var actions = Array.isArray(raw.actions) ? raw.actions.slice() : [];
    if (actions.length > MAX_ACTIONS) { actions = actions.slice(actions.length - MAX_ACTIONS); markTruncated(truncated, "actions"); }
    return shrinkReport({
      schema: 1, id: raw.id, time: raw.time, app: String(raw.app || ""), version: String(raw.version || ""),
      platform: raw.platform || "web", note: redactString(raw.note || ""),
      state: capState(raw.state === undefined ? null : raw.state, truncated),
      actions: redactSecrets(actions), logs: capLogs(redactSecrets(raw.logs), truncated),
      device: redactSecrets(raw.device || {}), seed: raw.seed === undefined ? null : redactSecrets(raw.seed),
      capture_errors: Array.isArray(raw.capture_errors) ? raw.capture_errors.map(function (e) { return redactString(e); }) : [], truncated: truncated,
    }, truncated);
  }
  function scrubHtml(html) {
    return String(html || "")
      .replace(/<script\b[^>]*>[\s\S]*?<\/script\s*>/gi, "")
      .replace(/(<input\b[^>]*?)\s+value\s*=\s*(?:"[^"]*"|'[^']*'|[^\s>]+)/gi, "$1")
      .replace(/(<textarea\b[^>]*>)[\s\S]*?(<\/textarea\s*>)/gi, "$1$2");
  }
  function replaceCanvases(doc, clone) {
    var live = doc.querySelectorAll("canvas"), copied = clone.querySelectorAll("canvas");
    for (var i = 0; i < copied.length; i += 1) {
      if (!live[i] || !doc.createElement || !copied[i].parentNode) continue;
      try {
        var img = doc.createElement("img");
        img.setAttribute("src", live[i].toDataURL("image/png"));
        img.setAttribute("width", String(live[i].width || 0));
        img.setAttribute("height", String(live[i].height || 0));
        copied[i].parentNode.replaceChild(img, copied[i]);
      } catch (_err) { /* tainted canvas */ }
    }
  }
  // Page copies are names-only by default: what a person typed or is shown about themselves stays on the device.
  var NAME_TAGS = /^(LABEL|BUTTON|H[1-6]|TH|LEGEND|SUMMARY|STYLE)$/, SAFE_ATTRS = /^(class|id|type|for|role|style|name)$/;
  function keepNamesOnly(el) {
    Array.from(el.attributes || []).forEach(function (a) { if (!SAFE_ATTRS.test(a.name)) el.removeAttribute(a.name); });
    Array.from(el.childNodes).forEach(function (node) {
      if (node.nodeType === 1) keepNamesOnly(node);
      else if (node.nodeType === 8) el.removeChild(node);
      else if (node.nodeType === 3 && !NAME_TAGS.test(el.nodeName) && node.textContent.trim()) node.textContent = "\u2026";
    });
  }
  function capturePageSnapshot(doc, fullText) {
    if (!doc || !doc.documentElement) return null;
    var clone = doc.documentElement.cloneNode(true);
    clone.querySelectorAll("script").forEach(function (el) { if (el.parentNode) el.parentNode.removeChild(el); });
    clone.querySelectorAll("input").forEach(function (el) { el.removeAttribute("value"); el.value = ""; });
    clone.querySelectorAll("textarea").forEach(function (el) { el.textContent = ""; });
    if (fullText) replaceCanvases(doc, clone); else keepNamesOnly(clone);
    return scrubHtml("<!doctype html>\n" + clone.outerHTML);
  }
  function readQueue(storage, key) {
    if (!storage) return [];
    try { var p = JSON.parse(storage.getItem(key) || "[]"); return Array.isArray(p) ? p : []; }
    catch (_err) { return []; }
  }
  function tryWriteQueue(storage, key, list) {
    if (!storage) return false;
    try { storage.setItem(key, JSON.stringify(list)); return true; } catch (_err) { return false; }
  }
  function removeOldestSent(list, targetLen) {
    var removed = 0;
    for (var i = 0; i < list.length && list.length > targetLen; ) {
      if (list[i] && list[i].sent === true) { list.splice(i, 1); removed += 1; } else { i += 1; }
    }
    return removed;
  }
  function dropOldestScreenshots(list, maxShots) {
    var shotIdx = [];
    for (var i = 0; i < list.length; i += 1) { if (list[i] && list[i].screenshot) shotIdx.push(i); }
    var dropped = 0;
    while (shotIdx.length > maxShots) {
      delete list[shotIdx.shift()].screenshot; dropped += 1;
    }
    return dropped;
  }
  function dropScreenshotsToFit(storage, key, list, item, priorDroppedShot, priorDroppedUnsent) {
    var dropped = priorDroppedShot || false, droppedUnsent = priorDroppedUnsent || 0;
    if (removeOldestSent(list, 0) > 0 && tryWriteQueue(storage, key, list)) {
      return { saved: true, droppedScreenshot: dropped, droppedUnsent: droppedUnsent, queue: list };
    }
    if (item && item.screenshot) {
      delete item.screenshot; dropped = true;
      if (tryWriteQueue(storage, key, list)) return { saved: true, droppedScreenshot: true, droppedUnsent: droppedUnsent, queue: list };
    }
    for (var i = 0; i < list.length; i += 1) {
      if (!list[i].screenshot) continue;
      delete list[i].screenshot; dropped = true;
      if (tryWriteQueue(storage, key, list)) return { saved: true, droppedScreenshot: true, droppedUnsent: droppedUnsent, queue: list };
    }
    return { saved: false, droppedScreenshot: dropped, droppedUnsent: droppedUnsent, queue: list };
  }
  function saveToQueue(queue, entry, storage, key) {
    var list = queue.map(function (it) { return Object.assign({}, it); }), item = Object.assign({}, entry);
    list.push(item);
    removeOldestSent(list, MAX_QUEUE_ITEMS);
    var droppedShot = false, droppedUnsent = 0;
    if (list.length > MAX_QUEUE_ITEMS) {
      droppedShot = dropOldestScreenshots(list, MAX_QUEUE_ITEMS) > 0;
    }
    if (tryWriteQueue(storage, key, list)) {
      return { saved: true, droppedScreenshot: droppedShot, droppedUnsent: droppedUnsent, queue: list };
    }
    return dropScreenshotsToFit(storage, key, list, item, droppedShot, droppedUnsent);
  }
  var MAX_SEND_BYTES = 2 * 1024 * 1024 - 4096, SEND_TIMEOUT_MS = 20000;
  var PERMANENT = { 400: true, 403: true, 413: true, 415: true };
  var inFlight = {};
  var RELAY_REASONS = {
    "github token rejected": "the upload token has expired or was refused",
    "github repo not found": "the report repository was not found",
    "github unreachable": "GitHub is not answering",
    "relay not configured": "the upload server is not set up",
    "unknown app": "the upload server does not know this app",
  };
  function reasonFor(status, error) {
    if (RELAY_REASONS[error]) return RELAY_REASONS[error];
    if (status === 413) return "too large to send";
    if (status === 429) return "too many reports at once";
    return status ? "the upload server answered " + status : "cannot reach the upload server";
  }
  function statusTextForResult(result) {
    // "Sent" only when the far end says it stored it for good: a host phone answering 2xx has not.
    if (result && result.sent === true) return result.delivered ? "Sent" : "Saved on the receiving device, not uploaded yet.";
    if (result && result.offline) return "Saved, not sent yet: no internet. Will send when online.";
    if (result && result.permanent) return "Not sent: " + result.reason + ". Kept on this device.";
    if (result && result.reason && result.reason !== "no_endpoint") return "Saved, not sent yet: " + result.reason + ".";
    return "Saved, not sent yet";
  }
  function buildReportFormData(entry, FormDataImpl) {
    var fd = new (FormDataImpl || FormData)();
    fd.append("report", JSON.stringify(entry.report));
    if (entry.screenshot) fd.append("screenshot", entry.screenshot);
    if (entry.page) fd.append("page", entry.page);
    return fd;
  }
  function entryBytes(entry) {
    return byteLength(JSON.stringify(entry.report || {})) + String(entry.screenshot || "").length + byteLength(entry.page || "");
  }
  function failedResult(res) {
    var status = res ? res.status : 0;
    function done(error) { return { sent: false, status: status, reason: reasonFor(status, error), permanent: !!PERMANENT[status] }; }
    if (!res || typeof res.json !== "function") return done();
    return Promise.resolve().then(function () { return res.json(); }).then(function (body) { return done(body && body.error); }, function () { return done(); });
  }
  function acceptedResult(res) {
    function done(body) { return { sent: true, status: res.status, delivered: !!(body && body.delivered) }; }
    if (typeof res.json !== "function") return done();
    return Promise.resolve().then(function () { return res.json(); }).then(done, function () { return done(); });
  }
  function postEntry(entry, endpoint, fetchFn, FormDataImpl) {
    if (entryBytes(entry) > MAX_SEND_BYTES) return Promise.resolve({ sent: false, status: 413, reason: reasonFor(413), permanent: true });
    var options = { method: "POST", body: buildReportFormData(entry, FormDataImpl) }, timer = null;
    if (typeof AbortController === "function") {
      var abort = new AbortController();
      options.signal = abort.signal;
      timer = setTimeout(function () { abort.abort(); }, SEND_TIMEOUT_MS);
    }
    var req;
    try { req = Promise.resolve(fetchFn(endpoint, options)); }
    catch (err) { req = Promise.reject(err); }
    return req.then(
      function (res) { clearTimeout(timer); return res && res.ok ? acceptedResult(res) : failedResult(res); },
      function () {
        clearTimeout(timer);
        var offline = typeof navigator !== "undefined" && navigator.onLine === false;
        return { sent: false, offline: offline, unreachable: !offline, reason: reasonFor(0) };
      }
    );
  }
  // One report id is only ever in the air once, so a second press or a retry joins the first send.
  function uploadEntry(entry, endpoint, fetchFn, FormDataImpl) {
    if (!endpoint) return Promise.resolve({ sent: false, reason: "no_endpoint" });
    var id = entry.report && entry.report.id;
    if (!id) return postEntry(entry, endpoint, fetchFn, FormDataImpl);
    var slot = endpoint + " " + id;
    if (!inFlight[slot]) {
      inFlight[slot] = postEntry(entry, endpoint, fetchFn, FormDataImpl).then(function (res) { delete inFlight[slot]; return res; });
    }
    return inFlight[slot];
  }
  // Always re-read before writing: reports saved while a send was in the air must survive it.
  function settleEntry(storage, key, id, result) {
    if (result.sent) return removeQueuedById(storage, key, id);
    if (!result.permanent) return;
    var list = readQueue(storage, key);
    list.forEach(function (it) { if (it.report && it.report.id === id) it.failed = result.reason; });
    tryWriteQueue(storage, key, list);
  }
  function flushQueue(options) {
    var storage = options.storage, key = options.key, endpoint = options.endpoint;
    if (!endpoint || !storage) return Promise.resolve({ sentCount: 0, remaining: storage ? readQueue(storage, key).length : 0 });
    var fetchFn = options.fetchFn || root.fetch.bind(root), sentCount = 0;
    var list = readQueue(storage, key).filter(function (it) { return it.report && !it.failed && !it.draft; });
    function next(idx) {
      if (idx >= list.length) return Promise.resolve({ sentCount: sentCount, remaining: readQueue(storage, key).length });
      return uploadEntry(list[idx], endpoint, fetchFn, options.FormDataImpl).then(function (res) {
        if (res.sent) sentCount += 1;
        settleEntry(storage, key, list[idx].report.id, res);
        return next(idx + 1);
      });
    }
    return next(0);
  }
  function removeQueuedById(storage, key, targetId) {
    tryWriteQueue(storage, key, readQueue(storage, key).filter(function (it) { return !(it.report && it.report.id === targetId); }));
  }
  var core = {
    MAX_ACTIONS: MAX_ACTIONS, MAX_LOGS: MAX_LOGS, MAX_LOG_LINE_BYTES: MAX_LOG_LINE_BYTES,
    MAX_QUEUE_ITEMS: MAX_QUEUE_ITEMS, MAX_REPORT_BYTES: MAX_REPORT_BYTES, MAX_STATE_BYTES: MAX_STATE_BYTES,
    buildReportFormData: buildReportFormData, byteLength: byteLength, capReport: capReport,
    capturePageSnapshot: capturePageSnapshot, flushQueue: flushQueue, isSecretKey: isSecretKey,
    isValidId: isValidId, makeId: makeId, normalizePngBase64: normalizePngBase64, readQueue: readQueue,
    redactSecrets: redactSecrets, redactString: redactString, saveToQueue: saveToQueue, scrubHtml: scrubHtml,
    settleEntry: settleEntry, statusTextForResult: statusTextForResult, truncateUtf8: truncateUtf8,
    tryWriteQueue: tryWriteQueue, uploadEntry: uploadEntry,
  };
  root.BugButtonCore = core;
  if (typeof module !== "undefined" && module.exports) module.exports = core;
})(typeof window !== "undefined" ? window : globalThis);
