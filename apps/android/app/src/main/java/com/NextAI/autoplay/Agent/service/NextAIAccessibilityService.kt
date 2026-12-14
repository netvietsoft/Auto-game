package com.NextAI.autoplay.Agent.service

import android.accessibilityservice.AccessibilityService
import android.accessibilityservice.GestureDescription
import android.content.Intent
import android.graphics.Path
import android.os.Handler
import android.os.Looper
import android.util.Log
import android.view.accessibility.AccessibilityEvent
import com.NextAI.autoplay.Agent.domain.GestureHumanizer

class NextAIAccessibilityService : AccessibilityService() {

    private val mainHandler = Handler(Looper.getMainLooper())

    override fun onCreate() {
        super.onCreate()
        instance = this
        Log.i(TAG, "NextAIAccessibilityService initialized successfully")
    }

    override fun onAccessibilityEvent(event: AccessibilityEvent?) {
        // Can be used to inspect active package name and game window changes
    }

    override fun onInterrupt() {
        Log.w(TAG, "NextAIAccessibilityService interrupted")
    }

    override fun onDestroy() {
        super.onDestroy()
        instance = null
        Log.i(TAG, "NextAIAccessibilityService destroyed")
    }

    /**
     * Executes a single click at (x, y) with humanized Bézier jitter.
     */
    fun performHumanizedTap(
        x: Float,
        y: Float,
        durationMs: Long = 15L,
        onComplete: (() -> Unit)? = null
    ) {
        val targetPoint = GestureHumanizer.humanizePoint(x, y, jitterRadiusPx = 5f)
        val path = Path().apply {
            moveTo(targetPoint.x, targetPoint.y)
        }

        val stroke = GestureDescription.StrokeDescription(path, 0L, durationMs.coerceAtLeast(1L))
        val gesture = GestureDescription.Builder().addStroke(stroke).build()

        dispatchGesture(gesture, object : GestureResultCallback() {
            override fun onCompleted(gestureDescription: GestureDescription?) {
                onComplete?.invoke()
            }

            override fun onCancelled(gestureDescription: GestureDescription?) {
                Log.w(TAG, "Tap gesture cancelled by system")
            }
        }, mainHandler)
    }

    /**
     * Executes a curved swipe gesture from start to end with humanized velocity.
     */
    fun performHumanizedSwipe(
        startX: Float,
        startY: Float,
        endX: Float,
        endY: Float,
        durationMs: Long = 350L,
        onComplete: (() -> Unit)? = null
    ) {
        val curvedPath = GestureHumanizer.createHumanizedSwipePath(startX, startY, endX, endY)
        val stroke = GestureDescription.StrokeDescription(curvedPath, 0L, durationMs.coerceAtLeast(50L))
        val gesture = GestureDescription.Builder().addStroke(stroke).build()

        dispatchGesture(gesture, object : GestureResultCallback() {
            override fun onCompleted(gestureDescription: GestureDescription?) {
                onComplete?.invoke()
            }

            override fun onCancelled(gestureDescription: GestureDescription?) {
                Log.w(TAG, "Swipe gesture cancelled by system")
            }
        }, mainHandler)
    }

    companion object {
        private const val TAG = "NextAIAccessibility"
        var instance: NextAIAccessibilityService? = null
            private set

        val isServiceRunning: Boolean
            get() = instance != null
    }
}
