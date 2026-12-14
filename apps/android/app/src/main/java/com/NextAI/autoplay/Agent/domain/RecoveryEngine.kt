package com.NextAI.autoplay.Agent.domain

/**
 * RecoveryEngine - Multi-Tier Recovery Ladder for handling game anomalies and crashes
 * Thang cứu hộ phục hồi tự động đa cấp độ khi game gặp sự cố hoặc đứng hình
 * 
 * Blueprint Reference: AI_Gaming_Agent_SaaS_V1_Master_Blueprint.txt - Section 29
 * Ladder:
 * R0 - Retry action (Thử lại thao tác)
 * R1 - Re-scan screen (Quét lại toàn bộ màn hình qua Vision)
 * R2 - Return previous state (Quay về trạng thái trước đó)
 * R3 - Navigate HOME (Bấm nút Home trong game / Trở về sảnh)
 * R4 - Restart mission (Khởi động lại nhiệm vụ hiện tại)
 * R5 - Restart target app (Khởi động lại ứng dụng game)
 * R6 - Pause & Alert user (Tạm dừng và gửi thông báo cho người dùng)
 */
enum class RecoveryLevel {
    R0_RETRY,
    R1_RESCAN,
    R2_PREV_STATE,
    R3_NAVIGATE_HOME,
    R4_RESTART_MISSION,
    R5_RESTART_APP,
    R6_PAUSE_ALERT
}

class RecoveryEngine(private val maxRetriesPerLevel: Int = 3) {

    private var currentLevel = RecoveryLevel.R0_RETRY
    private var levelAttemptCount = 0

    fun getNextRecoveryAction(errorDescription: String): RecoveryLevel {
        levelAttemptCount++
        if (levelAttemptCount > maxRetriesPerLevel) {
            levelAttemptCount = 1
            currentLevel = when (currentLevel) {
                RecoveryLevel.R0_RETRY -> RecoveryLevel.R1_RESCAN
                RecoveryLevel.R1_RESCAN -> RecoveryLevel.R2_PREV_STATE
                RecoveryLevel.R2_PREV_STATE -> RecoveryLevel.R3_NAVIGATE_HOME
                RecoveryLevel.R3_NAVIGATE_HOME -> RecoveryLevel.R4_RESTART_MISSION
                RecoveryLevel.R4_RESTART_MISSION -> RecoveryLevel.R5_RESTART_APP
                RecoveryLevel.R5_RESTART_APP -> RecoveryLevel.R6_PAUSE_ALERT
                RecoveryLevel.R6_PAUSE_ALERT -> RecoveryLevel.R6_PAUSE_ALERT
            }
        }
        return currentLevel
    }

    fun reset() {
        currentLevel = RecoveryLevel.R0_RETRY
        levelAttemptCount = 0
    }

    fun getCurrentLevel(): RecoveryLevel = currentLevel
}
