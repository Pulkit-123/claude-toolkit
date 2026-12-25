package bugbutton

import android.app.Activity
import android.app.Dialog
import android.content.Intent
import android.graphics.Bitmap
import android.graphics.Color
import android.graphics.drawable.GradientDrawable
import android.os.Build
import android.os.Handler
import android.os.Looper
import android.util.TypedValue
import android.view.Gravity
import android.view.KeyEvent
import android.view.PixelCopy
import android.view.View
import android.view.ViewGroup
import android.widget.Button
import android.widget.EditText
import android.widget.FrameLayout
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import android.widget.Toast
import java.io.ByteArrayOutputStream
import java.time.Instant
import java.util.Base64
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicBoolean
import kotlin.concurrent.thread

data class BugButtonConfig(
    val app: String,
    val version: String,
    val endpoint: String = "",
    val getState: (() -> Any?)? = null,
    val pause: (() -> Unit)? = null,
    val resume: (() -> Unit)? = null,
    /** Return true on screens showing personal data: no screenshot and no logcat are taken there. */
    val isPrivate: (() -> Boolean)? = null,
    /** Off unless the app has nothing personal on screen. */
    val picture: Boolean = false
)

/** Floating bug-icon button and dialog for Android Activities (no AndroidX). */
class BugButton private constructor(
    private val activity: Activity,
    private val store: BugStore,
    private val config: BugButtonConfig
) {
    private val mainHandler = Handler(Looper.getMainLooper())
    private val actions = ArrayDeque<Map<String, Any?>>()
    private var button: View? = null
    private var dialogOpen = false

    fun log(name: String, detail: Any? = null) {
        synchronized(actions) {
            actions.addLast(
                mapOf(
                    "t" to Instant.now().toString(),
                    "name" to name,
                    "detail" to BugStore.redact(detail)
                )
            )
            while (actions.size > BugStore.MAX_ACTIONS) actions.removeFirst()
        }
    }

    fun handleKeyEvent(event: KeyEvent): Boolean {
        val isShortcut = event.action == KeyEvent.ACTION_DOWN &&
            event.keyCode == KeyEvent.KEYCODE_B &&
            event.isCtrlPressed &&
            event.isShiftPressed
        if (isShortcut) {
            openReportDialog()
            return true
        }
        return false
    }

    fun openReportDialog() {
        if (dialogOpen || activity.isFinishing || activity.isDestroyed) return
        dialogOpen = true
        button?.isEnabled = false
        try {
            config.pause?.invoke()
        } catch (_: Exception) {
            // Keep capturing even if pause callback fails.
        }

        val errors = mutableListOf<String>()
        val state = captureState(errors)
        val actionCopy = synchronized(actions) { actions.toList() }
        val started = AtomicBoolean(false)
        val finishCapture: (String?, String?) -> Unit = { screenshotB64, shotErr ->
            if (started.compareAndSet(false, true)) {
                if (shotErr != null) errors.add(shotErr)
                saveAndShowAsync(state, actionCopy, screenshotB64, errors)
            }
        }
        try {
            if (isPrivateScreen()) finishCapture(null, PRIVATE_NOTE)
            else if (!config.picture) finishCapture(null, null)
            else captureScreenshotAsync(activity, MAX_SCREENSHOT_WIDTH, finishCapture)
        } catch (exc: Exception) {
            finishCapture(null, "screenshot: ${exc.message ?: exc.javaClass.simpleName}")
        }
    }

    // A failing check counts as private: better no picture than a leaked one.
    private fun isPrivateScreen(): Boolean = try { config.isPrivate?.invoke() == true } catch (_: Exception) { true }

    private fun saveAndShowAsync(
        state: Any?,
        actionCopy: List<Map<String, Any?>>,
        screenshotB64: String?,
        errors: MutableList<String>
    ) {
        try {
            thread(name = "bugbutton-save") {
                val saved = saveReportSafely(state, actionCopy, screenshotB64, errors)
                mainHandler.post {
                    if (saved != null) showDialog(saved) else showSaveFailedDialog(errors)
                }
            }
        } catch (exc: Exception) {
            errors.add("save: ${exc.message ?: exc.javaClass.simpleName}")
            mainHandler.post { showSaveFailedDialog(errors) }
        }
    }

    private fun saveReportSafely(
        state: Any?,
        actionCopy: List<Map<String, Any?>>,
        screenshotB64: String?,
        errors: MutableList<String>
    ): SavedReport? {
        return try {
            val logs = emptyList<String>() // logcat can hold anything the app printed, so it is not sent
            val id = BugStore.generateId()
            val reportJson = JsonCodec.stringify(
                mapOf(
                    "schema" to 1,
                    "id" to id,
                    "time" to Instant.now().toString(),
                    "app" to config.app,
                    "version" to config.version,
                    "platform" to "android",
                    "note" to "",
                    "state" to state,
                    "actions" to actionCopy,
                    "logs" to logs,
                    "device" to deviceInfo(),
                    "seed" to null,
                    "capture_errors" to errors,
                    "truncated" to emptyList<String>()
                )
            )
            store.save(reportJson, screenshotB64, null).also { store.hold(it.app, it.id) }
        } catch (exc: Exception) {
            errors.add("save: ${exc.message ?: exc.javaClass.simpleName}")
            null
        }
    }

    private fun mountButton() {
        val root = activity.findViewById<ViewGroup>(android.R.id.content) ?: return
        button = BugIcon.mount(activity, root) { openReportDialog() }
    }

    private fun initialStatusText(saved: SavedReport): String = when {
        config.endpoint.isBlank() -> "Cannot send from here: no upload address is set. Use Share."
        saved.droppedScreenshots > 0 -> "Saved, not sent yet (oldest screenshots dropped; all unsent kept)"
        saved.unsentOverCap -> "Saved, not sent yet (over 50 unsent kept)"
        else -> "Not sent. Press Send report to send it."
    }

    private fun makeDialogContainer(): LinearLayout = LinearLayout(activity).apply {
        orientation = LinearLayout.VERTICAL
        setPadding(dp(24), dp(16), dp(24), dp(16))
    }

    private fun makeLabel(text: String, sp: Float, top: Int = 0, bottom: Int = 0): TextView =
        TextView(activity).apply {
            this.text = text
            setTextSize(TypedValue.COMPLEX_UNIT_SP, sp)
            setPadding(0, dp(top), 0, dp(bottom))
        }

    private fun showDialog(saved: SavedReport) {
        if (activity.isFinishing || activity.isDestroyed) return onDialogDismissed()
        try {
            val dialog = Dialog(activity)
            val baseStatus = initialStatusText(saved)
            val status = makeLabel(baseStatus, 14f, bottom = 12)
            val noteInput = EditText(activity).apply {
                minLines = 3
                gravity = Gravity.TOP or Gravity.START
            }
            val container = makeDialogContainer().apply {
                addView(makeLabel("Report bug", 20f))
                addView(makeLabel("A report holds your note, app details, app state, recent steps, Android version and screen size" + (if (config.picture) " and a picture of this screen." else "."), 14f, top = 8, bottom = 8))
                addView(status)
                addView(makeLabel("What went wrong? (optional)", 14f, bottom = 4))
                addView(noteInput)
                addView(buildDialogButtons(dialog, saved, noteInput, status, baseStatus))
            }
            dialog.setContentView(ScrollView(activity).apply { addView(container) })
            // Back or a tap outside must not lose what was typed.
            dialog.setOnDismissListener {
                val note = noteInput.text.toString().trim()
                if (note.isNotEmpty()) runCatching { store.updateNote(saved.app, saved.id, note) }
                onDialogDismissed()
            }
            dialog.show()
        } catch (_: Exception) {
            onDialogDismissed()
        }
    }

    private fun showSaveFailedDialog(errors: List<String>) {
        if (activity.isFinishing || activity.isDestroyed) return onDialogDismissed()
        try {
            val dialog = Dialog(activity)
            val container = makeDialogContainer().apply {
                addView(makeLabel("Report bug", 20f))
                addView(makeLabel("Could not save", 14f, top = 8, bottom = 12))
                if (errors.isNotEmpty()) {
                    addView(makeLabel(BugStore.redactString(errors.joinToString("\n")), 14f, bottom = 12))
                }
                addView(Button(activity).apply {
                    text = "Close"
                    isAllCaps = false
                    setOnClickListener { dialog.dismiss() }
                })
            }
            dialog.setContentView(container)
            dialog.setOnDismissListener { onDialogDismissed() }
            dialog.show()
        } catch (_: Exception) {
            onDialogDismissed()
        }
    }

    private fun buildDialogButtons(
        dialog: Dialog,
        saved: SavedReport,
        noteInput: EditText,
        status: TextView,
        baseStatus: String
    ): LinearLayout {
        val row = LinearLayout(activity).apply {
            orientation = LinearLayout.VERTICAL
            gravity = Gravity.END
            setPadding(0, dp(16), 0, 0)
        }
        val shareBtn = Button(activity).apply {
            text = "Share"
            isAllCaps = false
            setOnClickListener {
                try {
                    val note = noteInput.text.toString().trim()
                    if (note.isNotEmpty()) store.updateNote(saved.app, saved.id, note)
                    shareZip(activity, store, saved.app, saved.id)
                } catch (_: Exception) {
                    status.text = "Could not share"
                }
            }
        }
        val closeBtn = Button(activity).apply {
            text = "Close"
            isAllCaps = false
            setOnClickListener {
                try {
                    val note = noteInput.text.toString().trim()
                    if (note.isNotEmpty()) store.updateNote(saved.app, saved.id, note)
                    toast("Kept, not sent")
                } catch (_: Exception) {
                    toast("Could not save the note")
                }
                dialog.dismiss()
            }
        }
        val saveBtn = Button(activity).apply {
            text = "Send report"
            visibility = if (config.endpoint.isBlank()) View.GONE else View.VISIBLE
            isAllCaps = false
            setOnClickListener {
                try {
                    store.updateNote(saved.app, saved.id, noteInput.text.toString().trim())
                    store.release(saved.app, saved.id)
                    status.text = baseStatus
                    isEnabled = false
                    uploadInBackground(saved, status, dialog)
                } catch (_: Exception) {
                    status.text = "Could not save"
                }
            }
        }
        noteInput.setOnKeyListener { _, keyCode, ev ->
            if (ev.action == KeyEvent.ACTION_DOWN && keyCode == KeyEvent.KEYCODE_ENTER && ev.isCtrlPressed) {
                saveBtn.performClick()
                true
            } else false
        }
        // Send sits right under the note so the keyboard does not cover it; deleting goes last.
        row.addView(saveBtn)
        row.addView(closeBtn)
        row.addView(shareBtn)
        row.addView(deleteButton("Delete", dialog) { store.delete(saved.app, saved.id) })
        row.addView(deleteButton("Delete all", dialog) { store.deleteAll(saved.app) })
        return row
    }

    // Deleting cannot be undone, so the same button has to be pressed twice.
    private fun deleteButton(label: String, dialog: Dialog, run: () -> Unit): Button = Button(activity).apply {
        text = label
        isAllCaps = false
        setOnClickListener {
            if (text == label) {
                text = "Press again to delete"
            } else {
                val done = runCatching(run).isSuccess
                toast(if (done) "Deleted" else "Could not delete")
                dialog.dismiss()
            }
        }
    }

    private fun uploadInBackground(saved: SavedReport, status: TextView, dialog: Dialog) {
        if (config.endpoint.isBlank()) {
            toast("Saved here, cannot send: no upload address is set")
            dialog.dismiss()
            return
        }
        status.text = "Sending\u2026"
        thread(name = "bugbutton-upload") {
            var reason: String? = null
            val isThisSent = try {
                reason = store.upload(config.endpoint, config.app).reason
                store.isSent(saved.app, saved.id)
            } catch (_: Exception) {
                false
            }
            mainHandler.post {
                // The box closes at once, so the result is told outside it.
                toast(if (isThisSent) "Sent" else "Saved, not sent yet" + (reason?.let { ": $it" } ?: ""))
                if (!activity.isFinishing && !activity.isDestroyed && dialog.isShowing) {
                    dialog.dismiss()
                } else {
                    onDialogDismissed()
                }
            }
        }
    }

    private fun toast(text: String) = Toast.makeText(activity, text, Toast.LENGTH_LONG).show()

    private fun onDialogDismissed() {
        if (!dialogOpen) return
        dialogOpen = false
        button?.isEnabled = true
        try {
            config.resume?.invoke()
        } catch (_: Exception) {
            // Do not crash app on resume hook error.
        }
    }

    private fun captureState(errors: MutableList<String>): Any? {
        return try {
            config.getState?.invoke()
        } catch (exc: Exception) {
            errors.add("state: ${exc.message ?: exc.javaClass.simpleName}")
            null
        }
    }

    private fun deviceInfo(): Map<String, Any?> = mapOf(
        "sdk" to Build.VERSION.SDK_INT,
        "screen" to if (activity.resources.configuration.smallestScreenWidthDp < 600) "small" else "large"
    )

    private fun dp(value: Int): Int =
        TypedValue.applyDimension(
            TypedValue.COMPLEX_UNIT_DIP,
            value.toFloat(),
            activity.resources.displayMetrics
        ).toInt()

    companion object {
        const val MAX_SCREENSHOT_WIDTH = 720
        private const val PRIVATE_NOTE = "private screen: no picture or logs taken"

        fun attach(activity: Activity, store: BugStore, config: BugButtonConfig): BugButton {
            val instance = BugButton(activity, store, config)
            activity.runOnUiThread { instance.mountButton() }
            if (config.endpoint.isNotBlank()) {
                thread(name = "bugbutton-retry") {
                    try {
                        store.upload(config.endpoint, config.app)
                    } catch (_: Exception) {
                        // Retry again on next report or app start.
                    }
                }
            }
            return instance
        }

        internal fun captureScreenshotAsync(
            activity: Activity,
            maxWidth: Int,
            onDone: (base64Png: String?, error: String?) -> Unit
        ) {
            val completed = AtomicBoolean(false)
            val finish: (String?, String?) -> Unit = { b64, err ->
                if (completed.compareAndSet(false, true)) onDone(b64, err)
            }
            val window = activity.window ?: return finish(null, "screenshot: no window")
            val decor = window.decorView
            if (decor.width <= 0 || decor.height <= 0) {
                return finish(null, "screenshot: empty view")
            }
            val bitmap = try {
                Bitmap.createBitmap(decor.width, decor.height, Bitmap.Config.ARGB_8888)
            } catch (exc: Exception) {
                return finish(null, "screenshot: ${exc.message ?: exc.javaClass.simpleName}")
            }
            try {
                PixelCopy.request(window, bitmap, { result ->
                    if (result != PixelCopy.SUCCESS) {
                        bitmap.recycle()
                        finish(null, "screenshot: PixelCopy failed ($result)")
                        return@request
                    }
                    var scaled: Bitmap? = null
                    try {
                        scaled = scaleToMaxWidth(bitmap, maxWidth)
                        val out = ByteArrayOutputStream()
                        scaled.compress(Bitmap.CompressFormat.PNG, 90, out)
                        finish(Base64.getEncoder().encodeToString(out.toByteArray()), null)
                    } catch (exc: Exception) {
                        finish(null, "screenshot: ${exc.message ?: exc.javaClass.simpleName}")
                    } finally {
                        if (scaled != null && scaled !== bitmap) scaled.recycle()
                        bitmap.recycle()
                    }
                }, Handler(Looper.getMainLooper()))
            } catch (exc: Exception) {
                bitmap.recycle()
                finish(null, "screenshot: ${exc.message ?: exc.javaClass.simpleName}")
            }
        }

        internal fun captureScreenshotBlocking(activity: Activity, maxWidth: Int): String {
            val latch = CountDownLatch(1)
            var result = ""
            activity.runOnUiThread {
                captureScreenshotAsync(activity, maxWidth) { b64, _ ->
                    result = b64 ?: ""
                    latch.countDown()
                }
            }
            latch.await(2, TimeUnit.SECONDS)
            return result
        }

        private fun scaleToMaxWidth(src: Bitmap, maxWidth: Int): Bitmap {
            if (src.width <= maxWidth) return src
            val newHeight = Math.max(1, (src.height.toLong() * maxWidth / src.width).toInt())
            return Bitmap.createScaledBitmap(src, maxWidth, newHeight, true)
        }

        internal fun shareZip(activity: Activity, store: BugStore, app: String, id: String) {
            val zipFile = store.zip(app, id)
            val uri = BugFileProvider.contentUri(activity, app, id)
            val intent = Intent(Intent.ACTION_SEND).apply {
                type = "application/zip"
                putExtra(Intent.EXTRA_STREAM, uri)
                putExtra(Intent.EXTRA_SUBJECT, "Bug report ${zipFile.name}")
                addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
            }
            activity.startActivity(Intent.createChooser(intent, "Share"))
        }
    }
}
