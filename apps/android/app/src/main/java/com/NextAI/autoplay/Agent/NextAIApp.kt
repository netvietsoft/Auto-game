package com.NextAI.autoplay.Agent

import android.app.Application
import com.NextAI.autoplay.Agent.data.NextAIDatabase

class NextAIApp : Application() {

    val database: NextAIDatabase by lazy {
        NextAIDatabase.getDatabase(this)
    }

    override fun onCreate() {
        super.onCreate()
        instance = this
    }

    companion object {
        lateinit var instance: NextAIApp
            private set
    }
}
