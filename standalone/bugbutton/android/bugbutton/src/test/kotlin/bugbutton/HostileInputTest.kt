package bugbutton

import java.io.File
import java.nio.file.Files
import kotlin.test.Test
import kotlin.test.assertFalse
import kotlin.test.assertTrue

/** Checks on what this app's copy changes: reports here arrive from other phones. */
class HostileInputTest {
    @Test(timeout = 20_000)
    fun `long hostile text does not stall the store`() {
        val root = Files.createTempDirectory("bugs-").toFile()
        try {
            val dots = "a.".repeat(400_000)
            val eyes = "eyJ-".repeat(100_000)
            val report = """{"schema":1,"id":"20261222-120000-abcd","app":"cards","platform":"web",""" +
                """"state":{"a":"$dots","b":"$eyes key","c":"token=hunter22"}}"""
            val page = "<!doctype html><script>".repeat(20_000) + "<input ".repeat(100_000)
            val saved = BugStore(root).save(report, null, page)
            assertFalse("hunter22" in File(saved.dir, "report.json").readText())
        } finally {
            root.deleteRecursively()
        }
    }

    @Test
    fun `a saved page cannot run or load anything`() {
        val root = Files.createTempDirectory("bugs-").toFile()
        try {
            val saved = BugStore(root).save(
                """{"schema":1,"id":"20261222-120000-abcd","app":"cards","platform":"web"}""",
                null,
                """<!doctype html><p onclick="x()">hi</p><script>bad()</script><input value="typed"><script src=e>""",
            )
            val page = File(saved.dir, "page.html").readText()
            assertTrue("default-src 'none'" in page)
            assertFalse("bad()" in page || "typed" in page || "src=e" in page)
        } finally {
            root.deleteRecursively()
        }
    }
}
