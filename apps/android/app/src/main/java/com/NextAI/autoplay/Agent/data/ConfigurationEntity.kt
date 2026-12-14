package com.NextAI.autoplay.Agent.data

import androidx.room.ColumnInfo
import androidx.room.Entity
import androidx.room.PrimaryKey

@Entity(tableName = "configurations")
data class ConfigurationEntity(
    @PrimaryKey(autoGenerate = true)
    val id: Int = 0,

    @ColumnInfo(name = "name")
    val name: String,

    @ColumnInfo(name = "stop_condition_checked")
    val stopConditionChecked: Int = 0, // 0: Infinite, 1: Time, 2: Cycles

    @ColumnInfo(name = "time_value")
    val timeValue: Int = 300, // Seconds

    @ColumnInfo(name = "number_of_cycles")
    val numberOfCycles: Int = 10,

    @ColumnInfo(name = "anti_detection")
    val antiDetection: Boolean = true, // Bézier curve humanized jitter

    @ColumnInfo(name = "is_ai_agent_mode")
    val isAiAgentMode: Boolean = false,

    @ColumnInfo(name = "created_at")
    val createdAt: Long = System.currentTimeMillis()
)
