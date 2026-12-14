package com.NextAI.autoplay.Agent.data

import androidx.room.ColumnInfo
import androidx.room.Entity
import androidx.room.PrimaryKey

@Entity(tableName = "app_settings")
data class AppSettingEntity(
    @PrimaryKey
    @ColumnInfo(name = "setting_key")
    val settingKey: String,

    @ColumnInfo(name = "setting_value")
    val settingValue: String,

    @ColumnInfo(name = "data_type")
    val dataType: String = "string",

    @ColumnInfo(name = "description")
    val description: String? = null
)
