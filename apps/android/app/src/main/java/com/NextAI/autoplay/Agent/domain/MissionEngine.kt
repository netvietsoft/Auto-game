package com.NextAI.autoplay.Agent.domain

/**
 * MissionEngine - Manages high-level game goals, state tracking & execution limits
 * Quản lý mục tiêu game cấp cao, theo dõi tiến độ và giới hạn vòng lặp
 * 
 * Blueprint Reference: AI_Gaming_Agent_SaaS_V1_Master_Blueprint.txt - Section 26
 * Brand: NextAI Technology (com.NextAI.autoplay.Agent)
 */
data class GameMission(
    val id: String,
    val name: String,
    val targetCount: Int = 100,
    var currentProgress: Int = 0,
    val maxDurationMinutes: Int = 240,
    val maxErrorsAllowed: Int = 20,
    var errorCount: Int = 0,
    var isCompleted: Boolean = false,
    var isFailed: Boolean = false,
    var failureReason: String? = null
)

class MissionEngine(private val mission: GameMission) {

    fun recordSuccess(actionsCompleted: Int = 1) {
        mission.currentProgress += actionsCompleted
        if (mission.currentProgress >= mission.targetCount) {
            mission.isCompleted = true
        }
    }

    fun recordError(reason: String) {
        mission.errorCount++
        if (mission.errorCount >= mission.maxErrorsAllowed) {
            mission.isFailed = true
            mission.failureReason = "Max errors exceeded ($reason)"
        }
    }

    fun canContinue(): Boolean {
        return !mission.isCompleted && !mission.isFailed
    }

    fun getProgressPercentage(): Float {
        if (mission.targetCount <= 0) return 100f
        return ((mission.currentProgress.toFloat() / mission.targetCount) * 100f).coerceIn(0f, 100f)
    }

    fun getMissionStatus(): String {
        return when {
            mission.isCompleted -> "COMPLETED"
            mission.isFailed -> "FAILED: ${mission.failureReason}"
            else -> "RUNNING (${mission.currentProgress}/${mission.targetCount} - ${String.format("%.1f", getProgressPercentage())}%)"
        }
    }
}
