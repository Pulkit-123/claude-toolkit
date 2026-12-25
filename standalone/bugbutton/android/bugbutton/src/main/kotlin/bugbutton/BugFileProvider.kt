package bugbutton

import android.content.ContentProvider
import android.content.ContentValues
import android.content.Context
import android.database.Cursor
import android.database.MatrixCursor
import android.net.Uri
import android.os.ParcelFileDescriptor
import android.provider.OpenableColumns
import java.io.File
import java.io.FileNotFoundException

/** Tiny read-only ContentProvider for sharing bug report zips without AndroidX FileProvider. */
class BugFileProvider : ContentProvider() {
    override fun onCreate(): Boolean = true

    override fun getType(uri: Uri): String = "application/zip"

    override fun openFile(uri: Uri, mode: String): ParcelFileDescriptor {
        if (mode != "r") throw SecurityException("BugFileProvider is read-only")
        val file = resolveSafeZip(uri)
        if (!file.isFile) throw FileNotFoundException("Report zip not found")
        return ParcelFileDescriptor.open(file, ParcelFileDescriptor.MODE_READ_ONLY)
    }

    override fun query(
        uri: Uri,
        projection: Array<out String>?,
        selection: String?,
        selectionArgs: Array<out String>?,
        sortOrder: String?
    ): Cursor {
        val file = resolveSafeZip(uri)
        val cols = projection ?: arrayOf(OpenableColumns.DISPLAY_NAME, OpenableColumns.SIZE)
        val cursor = MatrixCursor(cols, 1)
        val row = Array<Any?>(cols.size) { idx ->
            when (cols[idx]) {
                OpenableColumns.DISPLAY_NAME -> file.name
                OpenableColumns.SIZE -> if (file.isFile) file.length() else 0L
                else -> null
            }
        }
        cursor.addRow(row)
        return cursor
    }

    override fun insert(uri: Uri, values: ContentValues?): Uri? {
        throw UnsupportedOperationException("BugFileProvider is read-only")
    }

    override fun delete(uri: Uri, selection: String?, selectionArgs: Array<out String>?): Int {
        throw UnsupportedOperationException("BugFileProvider is read-only")
    }

    override fun update(uri: Uri, values: ContentValues?, selection: String?, selectionArgs: Array<out String>?): Int {
        throw UnsupportedOperationException("BugFileProvider is read-only")
    }

    private fun resolveSafeZip(uri: Uri): File {
        val ctx = context ?: throw IllegalStateException("Provider has no context")
        val segments = uri.pathSegments
        if (segments.size != 2) throw SecurityException("Invalid report URI")
        val app = segments[0]
        val fileName = segments[1]
        if (!BugStore.isSafeApp(app) || !fileName.endsWith(".zip")) {
            throw SecurityException("Invalid report zip path")
        }
        val id = fileName.removeSuffix(".zip")
        if (!BugStore.isValidId(id)) throw SecurityException("Invalid report id")

        val root = File(ctx.filesDir, DEFAULT_ROOT_DIR).canonicalFile
        val target = File(File(root, app), fileName).canonicalFile
        val rootPrefix = root.path + File.separator
        if (!target.path.startsWith(rootPrefix)) {
            throw SecurityException("Path escapes bug report root")
        }
        return target
    }

    companion object {
        const val DEFAULT_ROOT_DIR = "bugreports"

        fun authority(context: Context): String = "${context.packageName}.bugbutton.files"

        fun contentUri(context: Context, app: String, id: String): Uri {
            if (!BugStore.isSafeApp(app) || !BugStore.isValidId(id)) {
                throw IllegalArgumentException("Invalid app or report id")
            }
            return Uri.Builder()
                .scheme("content")
                .authority(authority(context))
                .appendPath(app)
                .appendPath("$id.zip")
                .build()
        }
    }
}
