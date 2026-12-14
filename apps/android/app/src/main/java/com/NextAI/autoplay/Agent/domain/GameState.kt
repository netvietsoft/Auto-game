package com.NextAI.autoplay.Agent.domain

enum class GameState {
    UNKNOWN,
    LOBBY_MENU,
    IN_COMBAT,
    VICTORY_REWARD,
    DEFEAT_RETRY,
    POPUP_AD_OR_DIALOG,
    PAUSED_BY_USER
}

data class DetectedEntity(
    val label: String,
    val confidence: Float,
    val left: Float,
    val top: Float,
    val right: Float,
    val bottom: Float
) {
    val centerX: Float get() = (left + right) / 2f
    val centerY: Float get() = (top + bottom) / 2f
}
