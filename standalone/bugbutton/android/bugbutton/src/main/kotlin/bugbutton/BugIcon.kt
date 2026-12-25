package bugbutton

import android.app.Activity
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.ColorFilter
import android.graphics.Paint
import android.graphics.Path
import android.graphics.PixelFormat
import android.graphics.drawable.Drawable
import android.view.Gravity
import android.view.View
import android.view.ViewGroup
import android.widget.FrameLayout

/** The corner button: a 32dp bug glyph inside a 48dp touch target. Drawn in code, so no resources to copy. */
internal object BugIcon {
    fun mount(activity: Activity, root: ViewGroup, onClick: () -> Unit): View {
        val density = activity.resources.displayMetrics.density
        fun px(dp: Int) = (dp * density).toInt()
        val view = View(activity).apply {
            background = Glyph()
            alpha = 0.75f
            contentDescription = "Report bug"
            isClickable = true
            isFocusable = true
            setOnClickListener { onClick() }
        }
        val margin = px(4)
        val params = FrameLayout.LayoutParams(px(48), px(48)).apply {
            gravity = Gravity.BOTTOM or Gravity.END
            setMargins(margin, margin, margin, margin)
        }
        // Edge-to-edge apps draw under the navigation bar, so stay above it.
        @Suppress("DEPRECATION")
        view.setOnApplyWindowInsetsListener { v, insets ->
            (v.layoutParams as? ViewGroup.MarginLayoutParams)?.let {
                it.setMargins(margin, margin, margin + insets.systemWindowInsetRight, margin + insets.systemWindowInsetBottom)
                v.layoutParams = it
            }
            insets
        }
        root.addView(view, params)
        return view
    }

    private class Glyph : Drawable() {
        private val paint = Paint(Paint.ANTI_ALIAS_FLAG)

        override fun draw(canvas: Canvas) {
            // Designed on a 48 unit square: a 32 unit disc with a 20 unit bug inside.
            val unit = bounds.width() / 48f
            canvas.save()
            canvas.translate(bounds.left.toFloat(), bounds.top.toFloat())
            canvas.scale(unit, unit)
            paint.style = Paint.Style.FILL
            paint.color = Color.parseColor("#1F6F5C")
            canvas.drawCircle(24f, 24f, 16f, paint)
            paint.style = Paint.Style.STROKE
            paint.color = Color.argb(180, 255, 255, 255)
            paint.strokeWidth = 1f
            canvas.drawCircle(24f, 24f, 16.5f, paint)
            canvas.translate(14f, 14f)
            canvas.scale(20f / 24f, 20f / 24f)
            paint.color = Color.WHITE
            paint.strokeWidth = 2f
            paint.strokeCap = Paint.Cap.ROUND
            paint.strokeJoin = Paint.Join.ROUND
            canvas.drawPath(bug, paint)
            canvas.restore()
        }

        override fun setAlpha(alpha: Int) { paint.alpha = alpha }
        override fun setColorFilter(filter: ColorFilter?) { paint.colorFilter = filter }
        @Deprecated("Deprecated in Java")
        override fun getOpacity(): Int = PixelFormat.TRANSLUCENT

        private val bug = Path().apply {
            addArc(9f, 6f, 15f, 12f, 180f, 180f)
            moveTo(8f, 10f); lineTo(16f, 10f); lineTo(16f, 15f)
            arcTo(8f, 11f, 16f, 19f, 0f, 180f, false); close()
            fun line(x1: Float, y1: Float, x2: Float, y2: Float) { moveTo(x1, y1); lineTo(x2, y2) }
            line(12f, 10f, 12f, 19f)
            line(8f, 12f, 4f, 10f); line(8f, 15f, 4f, 15f); line(9f, 18f, 5f, 21f)
            line(16f, 12f, 20f, 10f); line(16f, 15f, 20f, 15f); line(15f, 18f, 19f, 21f)
        }
    }
}
