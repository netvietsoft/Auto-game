package com.NextAI.autoplay.Agent

import com.NextAI.autoplay.Agent.domain.GestureHumanizer
import org.junit.Assert.assertTrue
import org.junit.Test

class GestureHumanizerTest {

    @Test
    fun testHumanizePoint_withinRadius() {
        val baseX = 500f
        val baseY = 1000f
        val maxJitter = 10f

        for (i in 0..100) {
            val point = GestureHumanizer.humanizePoint(baseX, baseY, maxJitter)
            val dx = point.x - baseX
            val dy = point.y - baseY
            val dist = Math.sqrt((dx * dx + dy * dy).toDouble()).toFloat()

            assertTrue("Jitter distance must be <= maxJitter ($dist vs $maxJitter)", dist <= maxJitter + 0.001f)
        }
    }

    @Test
    fun testHumanizeDelay_withinVariance() {
        val baseDelay = 300L
        for (i in 0..100) {
            val delay = GestureHumanizer.humanizeDelay(baseDelay, 0.15f)
            assertTrue("Delay must be between 250ms and 350ms (got $delay)", delay in 250..350)
        }
    }
}
