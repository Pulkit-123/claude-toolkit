package bugbutton

import java.nio.file.Files
import kotlin.test.Test
import kotlin.test.assertEquals

class AuditTest {
    @Test
    fun passwordsInsideAddressesAreRemoved() {
        assertEquals("postgres://[removed]@h/db", BugStore.redactString("postgres://u:hunter2@h/db"))
    }

    @Test
    fun aHeldReportIsNotSentAndCanBeDeleted() {
        val store = BugStore(Files.createTempDirectory("bugs").toFile())
        val saved = store.save("""{"schema":1,"id":"20261223-090000-ab12","app":"t","platform":"android"}""")
        store.hold(saved.app, saved.id)
        // Nothing listens on port 9: a held report must not even be tried, so there is no failure reason.
        assertEquals(null, store.upload("http://127.0.0.1:9/report").reason)
        store.delete(saved.app, saved.id)
        assertEquals(0, store.list("t").size)
    }
}
