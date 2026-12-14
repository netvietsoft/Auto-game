package com.NextAI.autoplay.Agent.ui

import android.content.Intent
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.provider.Settings
import android.widget.Toast
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.NextAI.autoplay.Agent.service.FloatingOverlayService
import com.NextAI.autoplay.Agent.service.NextAIAccessibilityService
import com.NextAI.autoplay.Agent.ui.theme.DarkBackground
import com.NextAI.autoplay.Agent.ui.theme.NextAIGamingAgentTheme

class MainActivity : ComponentActivity() {

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        setContent {
            NextAIGamingAgentTheme {
                MainAppScreen(
                    onRequestAccessibility = { openAccessibilitySettings() },
                    onRequestOverlay = { openOverlaySettings() },
                    onStartFloatingOverlay = { startFloatingOverlay() }
                )
            }
        }
    }

    private fun openAccessibilitySettings() {
        startActivity(Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS))
        Toast.makeText(this, "Vui lòng bật 'NextAI Auto Clicker Service'", Toast.LENGTH_LONG).show()
    }

    private fun openOverlaySettings() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.M) {
            val intent = Intent(
                Settings.ACTION_MANAGE_OVERLAY_PERMISSION,
                Uri.parse("package:$packageName")
            )
            startActivity(intent)
        }
    }

    private fun startFloatingOverlay() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.M && !Settings.canDrawOverlays(this)) {
            openOverlaySettings()
            return
        }
        if (!NextAIAccessibilityService.isServiceRunning) {
            openAccessibilitySettings()
            return
        }

        val intent = Intent(this, FloatingOverlayService::class.java)
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            startForegroundService(intent)
        } else {
            startService(intent)
        }
        Toast.makeText(this, "Đã mở thanh công cụ NextAI Gaming", Toast.LENGTH_SHORT).show()
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun MainAppScreen(
    onRequestAccessibility: () -> Unit,
    onRequestOverlay: () -> Unit,
    onStartFloatingOverlay: () -> Unit
) {
    var selectedTab by remember { mutableStateOf(0) }
    val tabs = listOf("Trang Chủ", "Chế Độ Đơn", "Đa Điểm", "AI Agent", "Cài Đặt")

    Scaffold(
        bottomBar = {
            NavigationBar(containerColor = MaterialTheme.colorScheme.surface) {
                tabs.forEachIndexed { index, title ->
                    NavigationBarItem(
                        selected = selectedTab == index,
                        onClick = { selectedTab = index },
                        label = { Text(title, maxLines = 1) },
                        icon = {
                            when (index) {
                                0 -> Icon(Icons.Default.Home, contentDescription = title)
                                1 -> Icon(Icons.Default.TouchApp, contentDescription = title)
                                2 -> Icon(Icons.Default.FormatListNumbered, contentDescription = title)
                                3 -> Icon(Icons.Default.SmartToy, contentDescription = title)
                                else -> Icon(Icons.Default.Settings, contentDescription = title)
                            }
                        }
                    )
                }
            }
        }
    ) { innerPadding ->
        Box(
            modifier = Modifier
                .fillMaxSize()
                .background(DarkBackground)
                .padding(innerPadding)
        ) {
            when (selectedTab) {
                0 -> HomeScreen(
                    onRequestAccessibility = onRequestAccessibility,
                    onRequestOverlay = onRequestOverlay,
                    onStartFloatingOverlay = onStartFloatingOverlay
                )
                1 -> SingleTargetScreen(onStartOverlay = onStartFloatingOverlay)
                2 -> MultiTargetScreen(onStartOverlay = onStartFloatingOverlay)
                3 -> AIAgentScreen(onStartOverlay = onStartFloatingOverlay)
                4 -> SettingsScreen()
            }
        }
    }
}
