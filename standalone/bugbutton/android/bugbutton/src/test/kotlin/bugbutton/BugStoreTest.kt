package bugbutton

import com.sun.net.httpserver.HttpServer
import java.io.File
import java.net.InetSocketAddress
import java.nio.charset.StandardCharsets
import java.nio.file.Files
import java.time.Instant
import java.util.zip.ZipFile
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith
import kotlin.test.assertFalse
import kotlin.test.assertNotNull
import kotlin.test.assertNull
import kotlin.test.assertTrue

class BugStoreTest {
    private val validPngB64 =
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="

    private fun withTempDir(block: (File) -> Unit) {
        val dir = Files.createTempDirectory("bugbutton-test-").toFile()
        try {
            block(dir)
        } finally {
            dir.deleteRecursively()
        }
    }

    private fun reportJson(
        id: String,
        app: String = "cards",
        platform: String = "android",
        note: String = "bug",
        extra: Map<String, Any?> = emptyMap()
    ): String {
        val map = LinkedHashMap<String, Any?>(
            mapOf(
                "schema" to 1,
                "id" to id,
                "time" to "2026-12-22T12:00:00Z",
                "app" to app,
                "version" to "1.0.0",
                "platform" to platform,
                "note" to note,
                "state" to emptyMap<String, Any?>(),
                "actions" to emptyList<Any?>(),
                "logs" to emptyList<String>(),
                "device" to emptyMap<String, Any?>(),
                "seed" to null,
                "capture_errors" to emptyList<String>(),
                "truncated" to emptyList<String>()
            )
        )
        map.putAll(extra)
        return JsonCodec.stringify(map)
    }

    private fun makeId(index: Int): String =
        String.format("20261222-12%02d00-%04x", index % 60, index)

    @Test
    fun idAndAppValidationWork() {
        val generated = BugStore.generateId(Instant.parse("2026-12-22T05:06:07Z"))
        assertTrue(BugStore.isValidId(generated))
        assertTrue(generated.startsWith("20261222-050607-"))
        assertFalse(BugStore.isValidId("../20261222-050607-ab12"))
        assertFalse(BugStore.isValidId("20261222-050607-AB12"))
        assertTrue(BugStore.isSafeApp("cards_1-dev"))
        assertFalse(BugStore.isSafeApp("../cards"))
    }

    @Test
    fun redactCoversNestedKeysHeadersKeyValuesAndTokens() {
        val jwt = "eyJ" + "hbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0.signature123456"
        val gh = "ghp_" + "1234567890abcdefghij1234567890"
        val sk = "sk-proj-" + "1234567890abcdefghij"
        val logLine = "Authorization: Bearer $jwt"
        val queryLine = "GET /api?api_key=mysecret&page=2"
        val cookieLine = "Cookie: sid=abc; theme=dark"
        val jsonLine = """{"password":"pw","ok":"yes"}"""

        assertEquals("Authorization: [removed]", BugStore.redactString(logLine))
        assertEquals("Bearer [removed]", BugStore.redactString("Bearer supersecret"))
        assertEquals("GET /api?api_key=[removed]&page=2", BugStore.redactString(queryLine))
        assertEquals("Cookie: [removed]", BugStore.redactString(cookieLine))
        assertEquals("""{"password":"[removed]","ok":"yes"}""", BugStore.redactString(jsonLine))
        assertEquals("tok=[removed]", BugStore.redactString("tok=$gh"))
        assertEquals("found [removed]", BugStore.redactString("found $sk"))
        assertEquals("normal score=42", BugStore.redactString("normal score=42"))

        @Suppress("UNCHECKED_CAST")
        val nested = BugStore.redact(
            mapOf(
                "ok" to "hello",
                "apiKey" to "123",
                "logs" to listOf(logLine)
            )
        ) as Map<String, Any?>
        assertEquals("hello", nested["ok"])
        assertEquals("[removed]", nested["apiKey"])
        assertEquals(listOf("Authorization: [removed]"), nested["logs"])
    }

    @Test
    fun capReportEnforcesLimitsAndRedactsNoteAndErrors() {
        val hugeState = mapOf("blob" to "x".repeat(BugStore.MAX_STATE_BYTES + 2000))
        val actions = (0 until 65).map { mapOf("t" to "t", "name" to "a$it", "detail" to null) }
        val logs = (0 until 315).map { "l$it:" + "y".repeat(2500) }
        val capped = BugStore.capReport(
            mapOf(
                "id" to "20261222-120000-abcd",
                "time" to "2026-12-22T12:00:00Z",
                "app" to "demo",
                "version" to "1.0",
                "platform" to "android",
                "note" to "Bearer secret123",
                "state" to hugeState,
                "actions" to actions,
                "logs" to logs,
                "capture_errors" to listOf("GET /x?token=abc")
            )
        )
        assertEquals("Bearer [removed]", capped["note"])
        assertEquals(listOf("GET /x?token=[removed]"), capped["capture_errors"])
        assertTrue((capped["actions"] as List<*>).size == BugStore.MAX_ACTIONS)
        assertTrue((capped["logs"] as List<*>).size <= BugStore.MAX_LOGS)
        val truncated = capped["truncated"] as List<*>
        assertTrue("actions" in truncated)
        assertTrue("logs" in truncated)
        assertTrue("state" in truncated)
        val bytes = JsonCodec.stringify(capped).toByteArray(StandardCharsets.UTF_8).size
        assertTrue(bytes <= BugStore.MAX_REPORT_BYTES)
    }

    @Test
    fun saveTracksSessionIdsAndPrunesSentFirstWithoutDeletingUnsent() = withTempDir { root ->
        val store = BugStore(root)
        val firstSentId = makeId(0)
        store.save(reportJson(firstSentId), validPngB64)
        assertTrue(store.wasCreatedInSession(firstSentId))
        assertFalse(store.wasCreatedInSession(makeId(999)))
        assertFalse(store.isSent("cards", firstSentId))

        // Simulate a confirmed upload for report 0 only.
        val firstDir = File(File(root, "cards"), firstSentId)
        File(firstDir, ".queued").delete()
        File(firstDir, ".sent").writeText("1", StandardCharsets.UTF_8)
        assertTrue(store.isSent("cards", firstSentId))

        for (i in 1..49) {
            store.save(reportJson(makeId(i)), validPngB64)
        }
        // Save #51: oldest SENT report (0) is removed first; all 50 unsent remain with screenshots.
        val saved51 = store.save(reportJson(makeId(50)), validPngB64)
        assertFalse(firstDir.exists())
        assertEquals(50, store.list("cards").size)
        assertEquals(0, saved51.droppedScreenshots)
        assertFalse(saved51.unsentOverCap)

        // Save #52: now 51 unsent remain; NONE are deleted and oldest screenshot (report 1) is dropped.
        val saved52 = store.save(reportJson(makeId(51)), validPngB64)
        assertEquals(51, store.list("cards").size)
        assertEquals(1, saved52.droppedScreenshots)
        assertTrue(saved52.unsentOverCap)
        val report1Dir = File(File(root, "cards"), makeId(1))
        assertTrue(File(report1Dir, "report.json").isFile)
        assertFalse(File(report1Dir, "screenshot.png").exists())
        assertTrue(File(saved52.dir, "screenshot.png").isFile)
    }

    @Test
    fun isAllowedLocalUrlAcceptsOnlyLoopbackHttp() {
        assertTrue(BugStore.isAllowedLocalUrl("http://127.0.0.1"))
        assertTrue(BugStore.isAllowedLocalUrl("http://127.0.0.1:8080/game/index.html"))
        assertFalse(BugStore.isAllowedLocalUrl("https://127.0.0.1:8080/"))
        assertFalse(BugStore.isAllowedLocalUrl("http://127.0.0.1.evil.com/"))
        assertFalse(BugStore.isAllowedLocalUrl("http://user@127.0.0.1:8080/"))
        assertFalse(BugStore.isAllowedLocalUrl("https://evil.example/"))
        assertFalse(BugStore.isAllowedLocalUrl(null))
        assertFalse(BugStore.isAllowedLocalUrl(" "))
    }

    @Test
    fun saveScrubsHtmlZipIncludesOnlyAllowedFilesAndUploadUsesSentMarker() = withTempDir { root ->
        val store = BugStore(root)
        val id = "20261222-120000-ab12"
        val html = "<html><body><script>alert(1)</script><input value=\"secret\"></body></html>"
        val saved = store.save(reportJson(id), validPngB64, html)
        val savedHtml = File(saved.dir, "page.html").readText(StandardCharsets.UTF_8)
        assertFalse(savedHtml.contains("<script"))
        assertFalse(savedHtml.contains("secret"))

        File(saved.dir, "extra.txt").writeText("ignore me", StandardCharsets.UTF_8)
        val zipFile = store.zip("cards", id)
        ZipFile(zipFile).use { zf ->
            assertNotNull(zf.getEntry("$id/report.json"))
            assertNotNull(zf.getEntry("$id/screenshot.png"))
            assertNotNull(zf.getEntry("$id/page.html"))
            assertNull(zf.getEntry("$id/extra.txt"))
        }

        val server = HttpServer.create(InetSocketAddress("127.0.0.1", 0), 0)
        var statusCode = 500
        server.createContext("/report") { exchange ->
            exchange.requestBody.readBytes()
            val body = "{}".toByteArray(StandardCharsets.UTF_8)
            exchange.sendResponseHeaders(statusCode, body.size.toLong())
            exchange.responseBody.use { it.write(body) }
        }
        server.start()
        try {
            val endpoint = "http://127.0.0.1:${server.address.port}/report"
            val fail = store.upload(endpoint, "cards")
            assertEquals(0, fail.sent)
            assertEquals(1, fail.remaining)
            assertFalse(store.isSent("cards", id))

            statusCode = 201
            val ok = store.upload(endpoint, "cards")
            assertEquals(1, ok.sent)
            assertEquals(0, ok.remaining)
            assertTrue(store.isSent("cards", id))
        } finally {
            server.stop(0)
        }
    }

    @Test
    fun jsonCodecRoundTripsAndRejectsMalformedInput() {
        val original = mapOf(
            "a" to "line1\n\"quoted\"",
            "b" to listOf(1L, 2.5, true, null)
        )
        val encoded = JsonCodec.stringify(original)
        assertEquals(original, JsonCodec.parse(encoded))
        assertEquals("null", JsonCodec.stringify(Double.NaN))
        assertEquals(listOf("hi"), JsonCodec.parse("[\"\\u0068\\u0069\"]"))
        assertFailsWith<IllegalArgumentException> { JsonCodec.parse("{\"a\":1} trailing") }
        assertFailsWith<IllegalArgumentException> { JsonCodec.parse("1..2") }
        assertFailsWith<IllegalArgumentException> { JsonCodec.parse("01") }
    }
}
