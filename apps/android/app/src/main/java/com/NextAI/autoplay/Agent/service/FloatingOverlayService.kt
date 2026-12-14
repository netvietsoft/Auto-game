package com.NextAI.autoplay.Agent.service

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.Service
import android.content.Context
import android.content.Intent
import android.graphics.Color
import android.graphics.PixelFormat
import android.os.Build
import android.os.IBinder
import android.view.Gravity
import android.view.LayoutInflater
import android.view.MotionEvent
import android.view.View
import android.view.WindowManager
import android.widget.FrameLayout
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.TextView
import androidx.core.app.NotificationCompat
import com.NextAI.autoplay.Agent.R

class FloatingOverlayService : Service() {

    private lateinit var windowManager: WindowManager
    private var floatingMenuView: View? = null
    private var isPlaying = false

    override fun onCreate() {
        super.onCreate()
        windowManager = getSystemService(Context.WINDOW_SERVICE) as WindowManager
        startForegroundServiceNotification()
        createFloatingToolbar()
    }

    private fun startForegroundServiceNotification() {
        val channelId = "nextai_overlay_channel"
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            val channel = NotificationChannel(
                channelId,
                "NextAI Overlay Controller",
                NotificationManager.IMPORTANCE_LOW
            )
            val manager = getSystemService(NotificationManager::class.java)
            manager.createNotificationChannel(channel)
        }

        val notification: Notification = NotificationCompat.Builder(this, channelId)
            .setContentTitle("NextAI Gaming Agent Active")
            .setContentText("Menu điều khiển đang hiển thị trên màn hình game")
            .setSmallIcon(android.R.drawable.ic_media_play)
            .build()

        startForeground(1001, notification)
    }

    private fun createFloatingToolbar() {
        val layoutFlag = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY
        } else {
            @Suppress("DEPRECATION")
            WindowManager.LayoutParams.TYPE_PHONE
        }

        val params = WindowManager.LayoutParams(
            WindowManager.LayoutParams.WRAP_CONTENT,
            WindowManager.LayoutParams.WRAP_CONTENT,
            layoutFlag,
            WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE,
            PixelFormat.TRANSLUCENT
        ).apply {
            gravity = Gravity.TOP or Gravity.START
            x = 50
            y = 300
        }

        // Programmatic floating menu layout
        val container = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setBackgroundColor(Color.parseColor("#CC111827"))
            setPadding(12, 16, 12, 16)
        }

        // Play / Pause Button
        val playBtn = TextView(this).apply {
            text = "▶ Play"
            setTextColor(Color.WHITE)
            textSize = 14f
            setPadding(16, 12, 16, 12)
            setBackgroundColor(Color.parseColor("#4F46E5"))
            setOnClickListener {
                isPlaying = !isPlaying
                text = if (isPlaying) "⏸ Pause" else "▶ Play"
                setBackgroundColor(if (isPlaying) Color.parseColor("#DC2626") else Color.parseColor("#4F46E5"))
            }
        }

        // Add Target Button (+)
        val addBtn = TextView(this).apply {
            text = "➕ Thêm Điểm"
            setTextColor(Color.WHITE)
            textSize = 13f
            setPadding(16, 12, 16, 12)
        }

        // AI Vision Toggle Button
        val aiBtn = TextView(this).apply {
            text = "🤖 AI Vision"
            setTextColor(Color.parseColor("#10B981"))
            textSize = 13f
            setPadding(16, 12, 16, 12)
        }

        // Close Overlay Button (X)
        val closeBtn = TextView(this).apply {
            text = "✕ Tắt Menu"
            setTextColor(Color.parseColor("#9CA3AF"))
            textSize = 13f
            setPadding(16, 12, 16, 12)
            setOnClickListener {
                stopSelf()
            }
        }

        container.addView(playBtn)
        container.addView(addBtn)
        container.addView(aiBtn)
        container.addView(closeBtn)

        // Drag to move floating menu
        container.setOnTouchListener(object : View.OnTouchListener {
            private var initialX = 0
            private var initialY = 0
            private var initialTouchX = 0f
            private var initialTouchY = 0f

            override fun onTouch(v: View?, event: MotionEvent): Boolean {
                when (event.action) {
                    MotionEvent.ACTION_DOWN -> {
                        initialX = params.x
                        initialY = params.y
                        initialTouchX = event.rawX
                        initialTouchY = event.rawY
                        return true
                    }
                    MotionEvent.ACTION_MOVE -> {
                        params.x = initialX + (event.rawX - initialTouchX).toInt()
                        params.y = initialY + (event.rawY - initialTouchY).toInt()
                        windowManager.updateViewLayout(container, params)
                        return true
                    }
                }
                return false
            }
        })

        floatingMenuView = container
        windowManager.addView(container, params)
    }

    override fun onDestroy() {
        super.onDestroy()
        floatingMenuView?.let {
            windowManager.removeView(it)
        }
    }

    override fun onBind(intent: Intent?): IBinder? = null
}
