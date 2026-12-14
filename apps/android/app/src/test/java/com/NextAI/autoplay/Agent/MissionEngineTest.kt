package com.NextAI.autoplay.Agent

import com.NextAI.autoplay.Agent.domain.GameMission
import com.NextAI.autoplay.Agent.domain.MissionEngine
import org.junit.Assert.*
import org.junit.Test

/**
 * Unit Test for MissionEngine
 * Kiểm thử tính đúng đắn của tiến độ và giới hạn lỗi trong Mission Engine
 */
class MissionEngineTest {

    @Test
    fun testMissionProgressAndCompletion() {
        val mission = GameMission(
            id = "MISSION_FARM_01",
            name = "Thu hoạch 100 nông sản",
            targetCount = 100
        )
        val engine = MissionEngine(mission)

        assertTrue(engine.canContinue())
        assertEquals(0f, engine.getProgressPercentage(), 0.01f)

        engine.recordSuccess(50)
        assertEquals(50f, engine.getProgressPercentage(), 0.01f)
        assertTrue(engine.canContinue())

        engine.recordSuccess(50)
        assertEquals(100f, engine.getProgressPercentage(), 0.01f)
        assertFalse(engine.canContinue())
        assertEquals("COMPLETED", engine.getMissionStatus())
    }

    @Test
    fun testMissionErrorLimit() {
        val mission = GameMission(
            id = "MISSION_FARM_02",
            name = "Test Error Guard",
            targetCount = 10,
            maxErrorsAllowed = 3
        )
        val engine = MissionEngine(mission)

        engine.recordError("Object missing")
        assertTrue(engine.canContinue())

        engine.recordError("Network timeout")
        assertTrue(engine.canContinue())

        engine.recordError("Screen frozen")
        assertFalse(engine.canContinue())
        assertTrue(engine.getMissionStatus().contains("FAILED"))
    }
}
