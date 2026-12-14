package com.NextAI.autoplay.Agent.data

import androidx.room.Dao
import androidx.room.Delete
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.Query
import androidx.room.Update
import kotlinx.coroutines.flow.Flow

@Dao
interface AutoClickerDao {

    @Query("SELECT * FROM configurations ORDER BY created_at DESC")
    fun getAllConfigurations(): Flow<List<ConfigurationEntity>>

    @Query("SELECT * FROM configurations WHERE id = :id")
    suspend fun getConfigurationById(id: Int): ConfigurationEntity?

    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun insertConfiguration(config: ConfigurationEntity): Long

    @Update
    suspend fun updateConfiguration(config: ConfigurationEntity)

    @Delete
    suspend fun deleteConfiguration(config: ConfigurationEntity)

    @Query("SELECT * FROM targets WHERE configuration_id = :configId ORDER BY target_order ASC")
    fun getTargetsForConfig(configId: Int): Flow<List<TargetEntity>>

    @Query("SELECT * FROM targets WHERE configuration_id = :configId ORDER BY target_order ASC")
    suspend fun getTargetsListForConfig(configId: Int): List<TargetEntity>

    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun insertTargets(targets: List<TargetEntity>)

    @Query("DELETE FROM targets WHERE configuration_id = :configId")
    suspend fun deleteTargetsByConfigId(configId: Int)

    // Settings
    @Query("SELECT * FROM app_settings WHERE setting_key = :key")
    suspend fun getSetting(key: String): AppSettingEntity?

    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun saveSetting(setting: AppSettingEntity)
}
