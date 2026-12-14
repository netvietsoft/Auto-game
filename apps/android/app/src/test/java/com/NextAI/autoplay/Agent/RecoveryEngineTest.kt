package com.NextAI.autoplay.Agent

import com.NextAI.autoplay.Agent.domain.RecoveryEngine
import com.NextAI.autoplay.Agent.domain.RecoveryLevel
import org.junit.Assert.*
import org.junit.Test

/**
 * Unit Test for RecoveryEngine
 * Kiểm thử tính năng leo thang phục hồi Recovery Ladder (R0 -> R6)
 */
class RecoveryEngineTest {

    @Test
    fun testRecoveryLadderEscalation() {
        val recoveryEngine = RecoveryEngine(maxRetriesPerLevel = 2)

        // R0 initial attempts
        assertEquals(RecoveryLevel.R0_RETRY, recoveryEngine.getNextRecoveryAction("Error 1"))
        assertEquals(RecoveryLevel.R0_RETRY, recoveryEngine.getNextRecoveryAction("Error 2"))

        // Escalates to R1
        assertEquals(RecoveryLevel.R1_RESCAN, recoveryEngine.getNextRecoveryAction("Error 3"))
        assertEquals(RecoveryLevel.R1_RESCAN, recoveryEngine.getNextRecoveryAction("Error 4"))

        // Escalates to R2
        assertEquals(RecoveryLevel.R2_PREV_STATE, recoveryEngine.getNextRecoveryAction("Error 5"))
        
        recoveryEngine.reset()
        assertEquals(RecoveryLevel.R0_RETRY, recoveryEngine.getCurrentLevel())
    }
}
