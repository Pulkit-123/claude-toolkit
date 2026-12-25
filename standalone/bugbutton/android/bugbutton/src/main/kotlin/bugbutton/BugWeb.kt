package bugbutton

import android.app.Activity
import android.webkit.JavascriptInterface
import android.webkit.WebView

/** Attaches window.BugBridge to a WebView so web/bugbutton.js can take screenshots and share zips. */
object BugWeb {
    fun attach(activity: Activity, webView: WebView, store: BugStore, app: String? = null) {
        if (app != null && !BugStore.isSafeApp(app)) {
            throw IllegalArgumentException("Invalid app name: $app")
        }
        webView.addJavascriptInterface(Bridge(activity, webView, store, app), "BugBridge")
    }

    private class Bridge(
        private val activity: Activity,
        private val webView: WebView,
        private val store: BugStore,
        private val app: String?
    ) {
        @JavascriptInterface
        fun screenshot(): String =
            BugButton.captureScreenshotBlocking(activity, BugButton.MAX_SCREENSHOT_WIDTH)

        @JavascriptInterface
        fun share(id: String) {
            if (!BugStore.isValidId(id)) return
            if (!store.wasCreatedInSession(id)) return
            val targetApp = app ?: store.findAppForId(id) ?: return
            activity.runOnUiThread {
                if (!BugStore.isAllowedLocalUrl(webView.url)) return@runOnUiThread
                try {
                    BugButton.shareZip(activity, store, targetApp, id)
                } catch (_: Exception) {
                    // Never crash the app from a WebView bridge call.
                }
            }
        }
    }
}
