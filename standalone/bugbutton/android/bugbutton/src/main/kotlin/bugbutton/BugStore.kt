package bugbutton

import java.io.File
import java.io.FileInputStream
import java.io.FileOutputStream
import java.io.OutputStreamWriter
import java.net.HttpURLConnection
import java.net.URI
import java.net.URL
import java.nio.charset.StandardCharsets
import java.security.SecureRandom
import java.time.Instant
import java.time.ZoneOffset
import java.time.format.DateTimeFormatter
import java.util.Base64
import java.util.Locale
import java.util.UUID
import java.util.concurrent.ConcurrentHashMap
import java.util.zip.ZipEntry
import java.util.zip.ZipOutputStream

data class SavedReport(
    val app: String,
    val id: String,
    val dir: File,
    val queued: Boolean,
    val droppedScreenshots: Int = 0,
    val unsentOverCap: Boolean = false
)
data class ReportRef(val app: String, val id: String, val dir: File, val queued: Boolean, val sent: Boolean = false)
data class UploadSummary(val sent: Int, val remaining: Int, val reason: String? = null)
data class PruneResult(val removed: Int, val droppedScreenshots: Int, val unsentOverCap: Boolean)

/** Pure JVM report store (zero Android imports). Safe to call from Android or a host server. */
class BugStore(val rootDir: File) {
    private val sessionIds: MutableSet<String> = ConcurrentHashMap.newKeySet()

    init {
        rootDir.mkdirs()
    }

    fun save(reportJson: String, screenshotBase64: String? = null, pageHtml: String? = null): SavedReport {
        val raw = JsonCodec.parse(reportJson) as? Map<*, *>
            ?: throw IllegalArgumentException("report.json must be a JSON object")
        val schema = (raw["schema"] as? Number)?.toInt()
        if (schema != 1) throw IllegalArgumentException("Unsupported schema: $schema")

        val id = raw["id"] as? String ?: throw IllegalArgumentException("Missing id")
        val app = raw["app"] as? String ?: throw IllegalArgumentException("Missing app")
        val platform = raw["platform"] as? String ?: throw IllegalArgumentException("Missing platform")
        if (!isValidId(id)) throw IllegalArgumentException("Invalid report id: $id")
        if (!isSafeApp(app)) throw IllegalArgumentException("Invalid app name: $app")
        if (platform !in ALLOWED_PLATFORMS) throw IllegalArgumentException("Invalid platform: $platform")

        val report = capReport(raw)
        val errors = asMutableStringList(report["capture_errors"])
        val pngBytes = decodeValidPng(screenshotBase64, errors)
        report["capture_errors"] = errors

        val appDir = safeChild(rootDir, app)
        val dir = safeChild(appDir, id)
        dir.mkdirs()
        File(dir, "report.json").writeText(JsonCodec.stringify(report), StandardCharsets.UTF_8)
        if (pngBytes != null) File(dir, "screenshot.png").writeBytes(pngBytes)
        if (pageHtml != null) File(dir, "page.html").writeText(inertPage(pageHtml), StandardCharsets.UTF_8)
        File(dir, QUEUED_MARKER).writeText("1", StandardCharsets.UTF_8)
        File(dir, SENT_MARKER).delete()
        sessionIds.add(id)

        val pruned = pruneWithResult(app, MAX_REPORTS)
        return SavedReport(
            app = app,
            id = id,
            dir = dir,
            queued = true,
            droppedScreenshots = pruned.droppedScreenshots,
            unsentOverCap = pruned.unsentOverCap
        )
    }

    fun wasCreatedInSession(id: String): Boolean = isValidId(id) && id in sessionIds

    fun isSent(app: String, id: String): Boolean {
        val dir = reportDir(app, id)
        return File(dir, SENT_MARKER).isFile && !File(dir, QUEUED_MARKER).isFile
    }

    /** Keep a capture without letting upload() send it, until release(). */
    fun hold(app: String, id: String) = File(reportDir(app, id), DRAFT_MARKER).writeText("1", StandardCharsets.UTF_8)

    fun release(app: String, id: String) {
        File(reportDir(app, id), DRAFT_MARKER).delete()
    }

    fun delete(app: String, id: String) {
        reportDir(app, id).deleteRecursively()
        File(safeChild(rootDir, app), "$id.zip").delete()
    }

    fun deleteAll(app: String) = list(app).forEach { delete(app, it.id) }

    fun updateNote(app: String, id: String, note: String) {
        val dir = reportDir(app, id)
        val reportFile = File(dir, "report.json")
        if (!reportFile.isFile) return
        val raw = JsonCodec.parse(reportFile.readText(StandardCharsets.UTF_8)) as? Map<*, *> ?: return
        val copy = LinkedHashMap<Any?, Any?>(raw)
        copy["note"] = note
        reportFile.writeText(JsonCodec.stringify(capReport(copy)), StandardCharsets.UTF_8)
    }

    fun zip(app: String, id: String): File {
        val dir = reportDir(app, id)
        if (!dir.isDirectory) throw IllegalArgumentException("Report not found: $app/$id")
        val dirPrefix = dir.canonicalPath + File.separator
        val zipFile = safeChild(safeChild(rootDir, app), "$id.zip")
        ZipOutputStream(FileOutputStream(zipFile)).use { zos ->
            for (name in ALLOWED_FILES) {
                val f = File(dir, name)
                if (!f.isFile || !f.canonicalPath.startsWith(dirPrefix)) continue
                zos.putNextEntry(ZipEntry("$id/$name"))
                FileInputStream(f).use { it.copyTo(zos) }
                zos.closeEntry()
            }
        }
        return zipFile
    }

    fun prune(app: String, maxReports: Int = MAX_REPORTS): Int =
        pruneWithResult(app, maxReports).removed

    fun pruneWithResult(app: String, maxReports: Int = MAX_REPORTS): PruneResult {
        if (!isSafeApp(app)) throw IllegalArgumentException("Invalid app name: $app")
        if (maxReports < 0) throw IllegalArgumentException("maxReports must be >= 0")
        val appDir = safeChild(rootDir, app)
        if (!appDir.isDirectory) return PruneResult(0, 0, false)
        val refs = list(app)
        if (refs.size <= maxReports) return PruneResult(0, 0, false)
        // Remove oldest SENT reports first; never delete an unsent report.
        val sentOldestFirst = refs.filter { it.sent }.sortedBy { it.id }
        var removed = 0
        for (ref in sentOldestFirst) {
            if (refs.size - removed <= maxReports) break
            ref.dir.deleteRecursively()
            File(appDir, "${ref.id}.zip").delete()
            removed += 1
        }
        val unsent = refs.filter { !it.sent }.sortedBy { it.id }
        val unsentOverCap = unsent.size > maxReports
        var droppedScreenshots = 0
        if (unsentOverCap) {
            val withShots = unsent.filter { File(it.dir, "screenshot.png").isFile }.toMutableList()
            while (withShots.size > maxReports) {
                val oldest = withShots.removeAt(0)
                if (File(oldest.dir, "screenshot.png").delete()) {
                    File(appDir, "${oldest.id}.zip").delete()
                    droppedScreenshots += 1
                }
            }
        }
        return PruneResult(removed, droppedScreenshots, unsentOverCap)
    }

    fun list(app: String): List<ReportRef> {
        if (!isSafeApp(app)) throw IllegalArgumentException("Invalid app name: $app")
        val appDir = safeChild(rootDir, app)
        if (!appDir.isDirectory) return emptyList()
        return appDir.listFiles()
            ?.filter { it.isDirectory && isValidId(it.name) && File(it, "report.json").isFile }
            ?.sortedBy { it.name }
            ?.map {
                val queued = File(it, QUEUED_MARKER).isFile
                val sent = !queued && File(it, SENT_MARKER).isFile
                ReportRef(app, it.name, it, queued = queued, sent = sent)
            }
            ?: emptyList()
    }

    fun findAppForId(id: String): String? {
        if (!isValidId(id)) return null
        val apps = rootDir.listFiles()?.filter { it.isDirectory && isSafeApp(it.name) } ?: return null
        return apps.firstOrNull { File(File(it, id), "report.json").isFile }?.name
    }

    fun queued(app: String? = null): List<ReportRef> {
        if (app != null) return list(app).filter { it.queued }
        val dirs = rootDir.listFiles()?.filter { it.isDirectory && isSafeApp(it.name) } ?: return emptyList()
        return dirs.flatMap { list(it.name) }.filter { it.queued }.sortedBy { it.id }
    }

    @Synchronized // a start-up retry and a Save must not post the same report twice
    fun upload(endpoint: String, app: String? = null): UploadSummary {
        val trimmed = endpoint.trim()
        val pending = queued(app)
        if (trimmed.isEmpty() || pending.isEmpty()) return UploadSummary(sent = 0, remaining = pending.size)
        var sentCount = 0
        var reason: String? = null
        for (ref in pending) {
            if (File(ref.dir, FAILED_MARKER).isFile) continue // too large: it can never succeed
            if (File(ref.dir, DRAFT_MARKER).isFile) continue // kept, but the person has not pressed Send
            val status = postMultipart(trimmed, ref.dir)
            if (status == HTTP_TOO_LARGE) File(ref.dir, FAILED_MARKER).writeText("1", StandardCharsets.UTF_8)
            if (status !in 200..299) reason = reasonFor(status)
            if (status in 200..299) {
                File(ref.dir, QUEUED_MARKER).delete()
                File(ref.dir, SENT_MARKER).writeText("1", StandardCharsets.UTF_8)
                sentCount += 1
            }
        }
        return UploadSummary(sent = sentCount, remaining = pending.size - sentCount, reason = reason)
    }

    private fun reportDir(app: String, id: String): File {
        if (!isSafeApp(app)) throw IllegalArgumentException("Invalid app name: $app")
        if (!isValidId(id)) throw IllegalArgumentException("Invalid report id: $id")
        return safeChild(safeChild(rootDir, app), id)
    }

    private fun reasonFor(status: Int): String = when (status) {
        0 -> "cannot reach the upload server"
        HTTP_TOO_LARGE -> "too large to send"
        429 -> "too many reports at once"
        502 -> "the upload server could not store it on GitHub"
        503 -> "the upload server is not set up"
        else -> "the upload server answered $status"
    }

    /** Returns the HTTP status, or 0 when there was no answer. */
    private fun postMultipart(endpoint: String, dir: File): Int {
        val reportFile = File(dir, "report.json")
        if (!reportFile.isFile) return 0
        val scheme = try { URI(endpoint).scheme } catch (_: Exception) { return 0 }
        if (!scheme.equals("http", ignoreCase = true) && !scheme.equals("https", ignoreCase = true)) {
            return 0
        }
        val boundary = "----bugbutton-${UUID.randomUUID()}"
        val conn = try {
            (URL(endpoint).openConnection() as HttpURLConnection).apply {
                requestMethod = "POST"
                doOutput = true
                connectTimeout = 10_000
                readTimeout = 15_000
                setRequestProperty("Content-Type", "multipart/form-data; boundary=$boundary")
            }
        } catch (_: Exception) {
            return 0
        }
        return try {
            OutputStreamWriter(conn.outputStream, StandardCharsets.UTF_8).use { writer ->
                writeField(writer, boundary, "report", reportFile.readText(StandardCharsets.UTF_8))
                val shot = File(dir, "screenshot.png")
                if (shot.isFile) {
                    val b64 = Base64.getEncoder().encodeToString(shot.readBytes())
                    writeField(writer, boundary, "screenshot", b64)
                }
                val page = File(dir, "page.html")
                if (page.isFile) {
                    writeField(writer, boundary, "page", page.readText(StandardCharsets.UTF_8))
                }
                writer.write("--$boundary--\r\n")
            }
            conn.responseCode
        } catch (_: Exception) {
            0
        } finally {
            conn.disconnect()
        }
    }

    private fun writeField(writer: OutputStreamWriter, boundary: String, name: String, value: String) {
        writer.write("--$boundary\r\n")
        writer.write("Content-Disposition: form-data; name=\"$name\"\r\n\r\n")
        writer.write(value)
        writer.write("\r\n")
    }

    companion object {
        const val MAX_ACTIONS = 20
        const val MAX_LOGS = 30
        const val MAX_LOG_LINE_BYTES = 2048
        const val MAX_STATE_BYTES = 204_800
        const val MAX_REPORT_BYTES = 1_048_576
        const val MAX_REPORTS = 50
        const val MAX_REDACT_CHARS = 4096

        private const val QUEUED_MARKER = ".queued"
        private const val SENT_MARKER = ".sent"
        private const val FAILED_MARKER = ".failed"
        private const val DRAFT_MARKER = ".draft"
        private const val HTTP_TOO_LARGE = 413
        private val PERSONAL_RULES = listOf(
            Regex("""[A-Za-z0-9._%+-]{1,64}@[A-Za-z0-9-]{1,63}(?:\.[A-Za-z0-9-]{1,63}){1,4}""") to "[removed]",
            Regex("""(^|[^\w.:-])\+?\d(?:[ -]?\d){9,14}(?![\w.:-])""") to "$1[removed]",
            Regex("""/(?:Users|home)/[^/\s"']{1,100}""") to "~"
        )
        private val URL_LOGIN = Regex("""(?i)(\b[a-z][a-z0-9+.-]{0,30}://)[^\s/@"']{1,200}:[^\s/@"']{1,200}@""")
        private const val PNG_B64_PREFIX = "iVBORw0KGgo"
        private val ALLOWED_PLATFORMS = setOf("android", "web", "python")
        private val ALLOWED_FILES = listOf("report.json", "screenshot.png", "page.html")
        private val SECRET_KEY_RE = Regex("key|token|secret|password|cookie|authorization", RegexOption.IGNORE_CASE)
        private val SECRET_STRING_RULES: List<Pair<Regex, (MatchResult) -> String>> = listOf(
            Regex("""(?i)\b(bearer)\s+[A-Za-z0-9._~+/=-]+""") to { m -> "${m.groupValues[1]} [removed]" },
            Regex("""(?i)\b(basic)\s+[A-Za-z0-9+/=]{8,}""") to { m -> "${m.groupValues[1]} [removed]" },
            Regex("""(?i)("(?:[^"]*(?:key|token|secret|password|cookie|authorization)[^"]*)"\s*:\s*)(?:"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*')""") to { m -> "${m.groupValues[1]}\"[removed]\"" },
            Regex("""(?i)\b(authorization|set-cookie|cookie)(\s*[:=]\s*)[^\r\n]+""") to { m -> "${m.groupValues[1]}${m.groupValues[2]}[removed]" },
            Regex("""(?i)(\b[A-Za-z0-9_.-]*(?:key|token|secret|password|cookie|authorization)[A-Za-z0-9_.-]*\s*[:=]\s*)(?!\[removed\](?:$|[\s&,;"'\]}]))(?:"[^"]*"|'[^']*'|[^\s&,;"'\]}]+)""") to { m -> "${m.groupValues[1]}[removed]" },
            Regex("""\b(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|sk-(?:proj-|ant-|live-|test-)?[A-Za-z0-9_-]{16,}|AKIA[0-9A-Z]{16}|xox[baprs]-[A-Za-z0-9-]{10,}|AIza[0-9A-Za-z_-]{20,}|eyJ[A-Za-z0-9_-]{8,}\.eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,})\b""") to { "[removed]" }
        )
        private val VALUE_ATTRIBUTE = Regex("\\svalue\\s*=\\s*(?:\"[^\"]*\"|'[^']*'|[^\\s>]+)", RegexOption.IGNORE_CASE)
        private const val PAGE_POLICY = "<!doctype html>\n<meta http-equiv=\"Content-Security-Policy\" " +
            "content=\"default-src 'none'; style-src 'unsafe-inline'; img-src data:\">\n"
        /** The rules that can only match beside a secret's name, and what makes any rule slow. */
        private val NAMED_RULES = 2..4
        private val BACKTRACKS_RE = Regex("key|token|secret|password|cookie|authorization|eyJ", RegexOption.IGNORE_CASE)
        private val ID_RE = Regex("^\\d{8}-\\d{6}-[a-z0-9]{4}$")
        private val APP_RE = Regex("^[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}$")
        private val B64_RE = Regex("^[A-Za-z0-9+/=]+$")
        private val ID_FORMATTER = DateTimeFormatter.ofPattern("yyyyMMdd-HHmmss").withZone(ZoneOffset.UTC)
        private val RNG = SecureRandom()

        fun isValidId(id: String): Boolean = ID_RE.matches(id)
        fun isSafeApp(app: String): Boolean = APP_RE.matches(app)
        fun isSecretKey(key: String): Boolean = SECRET_KEY_RE.containsMatchIn(key)

        fun isAllowedLocalUrl(url: String?): Boolean {
            if (url.isNullOrBlank()) return false
            val uri = try { URI(url) } catch (_: Exception) { return false }
            return uri.scheme.equals("http", ignoreCase = true) &&
                uri.host == "127.0.0.1" &&
                uri.rawUserInfo == null
        }

        fun generateId(now: Instant = Instant.now()): String {
            val bytes = ByteArray(2)
            RNG.nextBytes(bytes)
            val hex = bytes.joinToString("") { String.format(Locale.ROOT, "%02x", it) }
            return "${ID_FORMATTER.format(now)}-$hex"
        }

        fun redactString(text: String): String {
            // Reports arrive from the network and some rules backtrack badly on long hostile text. Those run only
            // when the text names a secret, and then on a bounded length.
            val named = BACKTRACKS_RE.containsMatchIn(text)
            var out = URL_LOGIN.replace(if (named) text.take(MAX_REDACT_CHARS) else text) { m -> "${m.groupValues[1]}[removed]@" }
            for ((index, rule) in SECRET_STRING_RULES.withIndex()) {
                if (named || index !in NAMED_RULES) out = rule.first.replace(out, rule.second)
            }
            for ((personal, replacement) in PERSONAL_RULES) out = personal.replace(out, replacement)
            return out
        }

        fun redact(value: Any?): Any? = when (value) {
            is String -> redactString(value)
            is Map<*, *> -> {
                val out = LinkedHashMap<String, Any?>()
                for ((k, v) in value) {
                    val key = k?.toString() ?: "null"
                    out[key] = if (isSecretKey(key)) "[removed]" else redact(v)
                }
                out
            }
            is Iterable<*> -> value.map { redact(it) }
            else -> value
        }

        fun capReport(raw: Map<*, *>): LinkedHashMap<String, Any?> {
            val truncated = asMutableStringList(raw["truncated"])
            val actions = capActions(raw["actions"], truncated)
            val logs = capLogs(raw["logs"], truncated)
            val state = capState(raw["state"], truncated)
            val report = LinkedHashMap<String, Any?>().apply {
                put("schema", 1)
                put("id", raw["id"]?.toString() ?: "")
                put("time", raw["time"]?.toString() ?: Instant.now().toString())
                put("app", raw["app"]?.toString() ?: "")
                put("version", raw["version"]?.toString() ?: "")
                put("platform", raw["platform"]?.toString() ?: "android")
                put("note", redactString(raw["note"]?.toString() ?: ""))
                put("state", state)
                put("actions", redact(actions))
                put("logs", logs)
                put("device", redact(raw["device"] ?: emptyMap<String, Any?>()))
                put("seed", redact(raw["seed"]))
                put("capture_errors", asMutableStringList(raw["capture_errors"]).map { redactString(it) })
                put("truncated", truncated)
            }
            return shrinkToLimit(report, truncated)
        }

        private fun capActions(raw: Any?, truncated: MutableList<String>): List<Any?> {
            val list = (raw as? List<*>)?.toMutableList() ?: return emptyList()
            if (list.size > MAX_ACTIONS) {
                markTruncated(truncated, "actions")
                return list.takeLast(MAX_ACTIONS)
            }
            return list
        }

        private fun capLogs(raw: Any?, truncated: MutableList<String>): MutableList<String> {
            val list = (raw as? List<*>) ?: return ArrayList()
            val trimmed = if (list.size > MAX_LOGS) {
                markTruncated(truncated, "logs")
                list.takeLast(MAX_LOGS)
            } else list
            val out = ArrayList<String>(trimmed.size)
            for (item in trimmed) {
                val text = redactString(item?.toString() ?: "")
                if (utf8Bytes(text) > MAX_LOG_LINE_BYTES) {
                    markTruncated(truncated, "logs")
                    out.add(truncateUtf8(text, MAX_LOG_LINE_BYTES))
                } else {
                    out.add(text)
                }
            }
            return out
        }

        private fun capState(raw: Any?, truncated: MutableList<String>): Any? {
            val redacted = redact(raw)
            val serialized = JsonCodec.stringify(redacted)
            if (utf8Bytes(serialized) <= MAX_STATE_BYTES) return redacted
            markTruncated(truncated, "state")
            return mapOf("_truncated" to true, "preview" to truncateUtf8(serialized, MAX_STATE_BYTES - 64))
        }

        private fun shrinkToLimit(report: LinkedHashMap<String, Any?>, truncated: MutableList<String>): LinkedHashMap<String, Any?> {
            @Suppress("UNCHECKED_CAST")
            val logs = report["logs"] as MutableList<String>
            while (utf8Bytes(JsonCodec.stringify(report)) > MAX_REPORT_BYTES && logs.isNotEmpty()) {
                logs.removeAt(0)
                markTruncated(truncated, "logs")
                markTruncated(truncated, "report")
            }
            @Suppress("UNCHECKED_CAST")
            val actions = (report["actions"] as? List<Any?>)?.toMutableList() ?: ArrayList()
            while (utf8Bytes(JsonCodec.stringify(report)) > MAX_REPORT_BYTES && actions.isNotEmpty()) {
                actions.removeAt(0)
                report["actions"] = actions
                markTruncated(truncated, "actions")
                markTruncated(truncated, "report")
            }
            if (utf8Bytes(JsonCodec.stringify(report)) > MAX_REPORT_BYTES && report["state"] != null) {
                report["state"] = mapOf("_truncated" to true)
                markTruncated(truncated, "state")
                markTruncated(truncated, "report")
            }
            val note = report["note"] as? String
            if (utf8Bytes(JsonCodec.stringify(report)) > MAX_REPORT_BYTES && !note.isNullOrEmpty()) {
                report["note"] = truncateUtf8(note, MAX_LOG_LINE_BYTES)
                markTruncated(truncated, "note")
                markTruncated(truncated, "report")
            }
            return report
        }

        private fun decodeValidPng(raw: String?, errors: MutableList<String>): ByteArray? {
            if (raw.isNullOrBlank()) return null
            var cleaned = raw.trim()
            val prefix = "data:image/png;base64,"
            if (cleaned.startsWith(prefix, ignoreCase = true)) cleaned = cleaned.substring(prefix.length)
            cleaned = cleaned.replace(Regex("\\s+"), "")
            if (!cleaned.startsWith(PNG_B64_PREFIX) || !B64_RE.matches(cleaned)) {
                errors.add("screenshot: invalid png base64")
                return null
            }
            return try {
                Base64.getDecoder().decode(cleaned)
            } catch (_: IllegalArgumentException) {
                errors.add("screenshot: base64 decode failed")
                null
            }
        }

        /**
         * A page sent over the network is opened on a computer later: the policy line stops anything in it from
         * running or loading. The patterns stop at the next tag or the end, so hostile input cannot stall them.
         */
        private fun inertPage(html: String): String = PAGE_POLICY + html
            .replace(Regex("^\\s*<!doctype[^<>]*>", RegexOption.IGNORE_CASE), "")
            .replace(Regex("<script\\b[\\s\\S]*?(?:</script\\s*>|$)", RegexOption.IGNORE_CASE), "")
            .replace(Regex("<input\\b[^<>]*", RegexOption.IGNORE_CASE)) { it.value.replace(VALUE_ATTRIBUTE, " ") }
            .replace(Regex("(<textarea\\b[^<>]*>)[\\s\\S]*?(</textarea\\s*>|$)", RegexOption.IGNORE_CASE), "$1$2")

        private fun safeChild(parent: File, name: String): File {
            val child = File(parent, name)
            val parentPath = parent.canonicalPath + File.separator
            if (!child.canonicalPath.startsWith(parentPath)) {
                throw SecurityException("Path escapes root directory: $name")
            }
            return child
        }

        private fun asMutableStringList(raw: Any?): MutableList<String> =
            (raw as? Iterable<*>)?.mapNotNull { it?.toString() }?.toMutableList() ?: ArrayList()

        private fun markTruncated(list: MutableList<String>, name: String) {
            if (name !in list) list.add(name)
        }

        private fun utf8Bytes(s: String): Int = s.toByteArray(StandardCharsets.UTF_8).size

        private fun truncateUtf8(s: String, maxBytes: Int): String {
            val bytes = s.toByteArray(StandardCharsets.UTF_8)
            if (bytes.size <= maxBytes) return s
            var end = maxBytes
            while (end > 0 && (bytes[end].toInt() and 0xC0) == 0x80) end -= 1
            return String(bytes, 0, end, StandardCharsets.UTF_8)
        }
    }
}
