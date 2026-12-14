package com.NextAI.autoplay.Agent.domain

import android.graphics.Path
import android.graphics.PointF
import java.util.Random

/**
 * NextAI GestureHumanizer Engine
 * Generates natural Bézier curve swipe trajectories, micro-jitter on taps,
 * and biological random delays to make automation indistinguishable from real human fingers.
 */
object GestureHumanizer {

    private val random = Random()

    /**
     * Creates a human-like tap Point with random micro-jitter within given radius.
     */
    fun humanizePoint(baseX: Float, baseY: Float, jitterRadiusPx: Float = 6f): PointF {
        val angle = random.nextFloat() * 2 * Math.PI
        val distance = (random.nextFloat() * jitterRadiusPx)
        val offsetX = (Math.cos(angle) * distance).toFloat()
        val offsetY = (Math.sin(angle) * distance).toFloat()
        return PointF(baseX + offsetX, baseY + offsetY)
    }

    /**
     * Builds a natural curved swipe path using Cubic Bézier curve interpolation.
     */
    fun createHumanizedSwipePath(
        startX: Float,
        startY: Float,
        endX: Float,
        endY: Float,
        jitterPx: Float = 8f
    ): Path {
        val path = Path()
        val start = humanizePoint(startX, startY, jitterPx)
        val end = humanizePoint(endX, endY, jitterPx)

        path.moveTo(start.x, start.y)

        // Generate dynamic control points with curvature
        val midX = (start.x + end.x) / 2f
        val midY = (start.y + end.y) / 2f

        val dx = end.x - start.x
        val dy = end.y - start.y
        val normalX = -dy * 0.15f * (if (random.nextBoolean()) 1 else -1)
        val normalY = dx * 0.15f * (if (random.nextBoolean()) 1 else -1)

        val cp1X = start.x + dx * 0.33f + normalX + (random.nextFloat() * 4 - 2)
        val cp1Y = start.y + dy * 0.33f + normalY + (random.nextFloat() * 4 - 2)

        val cp2X = start.x + dx * 0.66f + normalX * 0.5f + (random.nextFloat() * 4 - 2)
        val cp2Y = start.y + dy * 0.66f + normalY * 0.5f + (random.nextFloat() * 4 - 2)

        path.cubicTo(cp1X, cp1Y, cp2X, cp2Y, end.x, end.y)
        return path
    }

    /**
     * Generates a biological random delay around the target delay (e.g. 300ms -> 285ms..330ms).
     */
    fun humanizeDelay(baseDelayMs: Long, variancePercent: Float = 0.12f): Long {
        val maxOffset = (baseDelayMs * variancePercent).toLong().coerceAtLeast(5L)
        val offset = (random.nextFloat() * 2 - 1) * maxOffset
        return (baseDelayMs + offset.toLong()).coerceAtLeast(10L)
    }
}
