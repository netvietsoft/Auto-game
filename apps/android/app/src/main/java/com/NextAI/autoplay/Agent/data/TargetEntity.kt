package com.NextAI.autoplay.Agent.data

import androidx.room.ColumnInfo
import androidx.room.Entity
import androidx.room.ForeignKey
import androidx.room.Index
import androidx.room.PrimaryKey

@Entity(
    tableName = "targets",
    foreignKeys = [
        ForeignKey(
            entity = ConfigurationEntity::class,
            parentColumns = ["id"],
            childColumns = ["configuration_id"],
            onDelete = ForeignKey.CASCADE
        )
    ],
    indices = [Index(value = ["configuration_id"])]
)
data class TargetEntity(
    @PrimaryKey(autoGenerate = true)
    val id: Int = 0,

    @ColumnInfo(name = "configuration_id")
    val configurationId: Int,

    @ColumnInfo(name = "target_order")
    val targetOrder: Int,

    @ColumnInfo(name = "type")
    val type: Int = 0, // 0: Click, 1: Swipe Gesture

    @ColumnInfo(name = "x_pos")
    val xPos: Int,

    @ColumnInfo(name = "y_pos")
    val yPos: Int,

    @ColumnInfo(name = "x_pos1")
    val xPos1: Int = -1,

    @ColumnInfo(name = "y_pos1")
    val yPos1: Int = -1,

    @ColumnInfo(name = "delay_value")
    val delayValue: Int = 300,

    @ColumnInfo(name = "delay_unit")
    val delayUnit: Int = 0, // 0: ms, 1: s, 2: min

    @ColumnInfo(name = "duration")
    val duration: Int = 0 // Swipe stroke duration in ms
)
