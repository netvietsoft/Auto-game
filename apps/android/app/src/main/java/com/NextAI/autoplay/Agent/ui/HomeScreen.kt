package com.NextAI.autoplay.Agent.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.NextAI.autoplay.Agent.service.NextAIAccessibilityService
import com.NextAI.autoplay.Agent.ui.theme.*

@Composable
fun HomeScreen(
    onRequestAccessibility: () -> Unit,
    onRequestOverlay: () -> Unit,
    onStartFloatingOverlay: () -> Unit
) {
    val scrollState = rememberScrollState()

    Column(
        modifier = Modifier
            .fillMaxSize()
            .padding(20.dp)
            .verticalScroll(scrollState),
        verticalArrangement = Arrangement.spacedBy(16.dp)
    ) {
        // Hero Header Banner
        Card(
            modifier = Modifier.fillMaxWidth(),
            shape = RoundedCornerShape(24.dp),
            colors = CardDefaults.cardColors(containerColor = Color.Transparent)
        ) {
            Box(
                modifier = Modifier
                    .background(
                        Brush.linearGradient(
                            listOf(PrimaryIndigoDark, SecondaryViolet)
                        )
                    )
                    .padding(24.dp)
            ) {
                Column {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Text(
                            text = "NextAI Auto Gaming",
                            fontSize = 22.sp,
                            fontWeight = FontWeight.ExtraBold,
                            color = TextWhite
                        )
                        Spacer(modifier = Modifier.weight(1f))
                        Surface(
                            shape = RoundedCornerShape(8.dp),
                            color = AccentEmerald.copy(alpha = 0.2f)
                        ) {
                            Text(
                                text = "v1.0 Pro",
                                modifier = Modifier.padding(horizontal = 8.dp, vertical = 4.dp),
                                color = AccentEmerald,
                                fontSize = 11.sp,
                                fontWeight = FontWeight.Bold
                            )
                        }
                    }
                    Spacer(modifier = Modifier.height(8.dp))
                    Text(
                        text = "Tự động chơi game & nhấp chuột thông minh với công nghệ AI Vision Perception và cử chỉ Bézier chống ban.",
                        color = TextWhite.copy(alpha = 0.85f),
                        fontSize = 13.sp,
                        lineHeight = 18.sp
                    )
                }
            }
        }

        // Permission Status Section
        Text(
            text = "TRẠNG THÁI QUYỀN HỆ THỐNG",
            fontSize = 12.sp,
            fontWeight = FontWeight.Bold,
            color = TextGray,
            letterSpacing = 1.sp
        )

        val isServiceOn = NextAIAccessibilityService.isServiceRunning
        Card(
            modifier = Modifier.fillMaxWidth(),
            shape = RoundedCornerShape(16.dp),
            colors = CardDefaults.cardColors(containerColor = DarkSurface)
        ) {
            Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Column {
                        Text(text = "Quyền Accessibility", fontWeight = FontWeight.Bold, color = TextWhite, fontSize = 14.sp)
                        Text(
                            text = if (isServiceOn) "Đã bật (Sẵn sàng)" else "Chưa kích hoạt",
                            color = if (isServiceOn) AccentEmerald else AccentRose,
                            fontSize = 12.sp
                        )
                    }
                    if (!isServiceOn) {
                        Button(
                            onClick = onRequestAccessibility,
                            colors = ButtonDefaults.buttonColors(containerColor = PrimaryIndigo)
                        ) {
                            Text("Bật ngay", fontSize = 12.sp)
                        }
                    }
                }

                Divider(color = DarkBorder)

                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Column {
                        Text(text = "Quyền Hiển Thị Trên Ứng Dụng (Overlay)", fontWeight = FontWeight.Bold, color = TextWhite, fontSize = 14.sp)
                        Text(text = "Cần thiết để vẽ menu nổi", color = TextGray, fontSize = 12.sp)
                    }
                    Button(
                        onClick = onRequestOverlay,
                        colors = ButtonDefaults.buttonColors(containerColor = DarkCard)
                    ) {
                        Text("Cài đặt", fontSize = 12.sp, color = TextWhite)
                    }
                }
            }
        }

        // Quick Launch Floating Menu Button
        Button(
            onClick = onStartFloatingOverlay,
            modifier = Modifier
                .fillMaxWidth()
                .height(56.dp),
            shape = RoundedCornerShape(16.dp),
            colors = ButtonDefaults.buttonColors(containerColor = PrimaryIndigo)
        ) {
            Icon(Icons.Default.PlayArrow, contentDescription = null)
            Spacer(modifier = Modifier.width(8.dp))
            Text(
                text = "MỞ MENU ĐIỀU KHIỂN NỔI (OVERLAY)",
                fontWeight = FontWeight.Bold,
                fontSize = 14.sp
            )
        }
    }
}
