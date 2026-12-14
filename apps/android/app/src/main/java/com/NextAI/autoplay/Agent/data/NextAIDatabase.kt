package com.NextAI.autoplay.Agent.data

import android.content.Context
import androidx.room.Database
import androidx.room.Room
import androidx.room.RoomDatabase

@Database(
    entities = [
        ConfigurationEntity::class,
        TargetEntity::class,
        AppSettingEntity::class
    ],
    version = 1,
    exportSchema = false
)
abstract class NextAIDatabase : RoomDatabase() {

    abstract fun autoClickerDao(): AutoClickerDao

    companion object {
        @Volatile
        private var INSTANCE: NextAIDatabase? = null

        fun getDatabase(context: Context): NextAIDatabase {
            return INSTANCE ?: synchronized(this) {
                val instance = Room.databaseBuilder(
                    context.applicationContext,
                    NextAIDatabase::class.java,
                    "nextai_autoplay_agent.db"
                ).fallbackToDestructiveMigration().build()
                INSTANCE = instance
                instance
            }
        }
    }
}
