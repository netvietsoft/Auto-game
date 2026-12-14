package com.NextAI.autoplay.Agent.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.AutoAwesome
import androidx.compose.material.icons.filled.SmartToy
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.NextAI.autoplay.Agent.ui.theme.*

@Composable
fun AIAgentScreen(onStartOverlay: () -> Unit) {
    var selectedEngine by remember { mutableStateOf(0) } // 0: On-Device Vision, 1: Cloud VLM

    Column(
        modifier = Modifier
            .fillMaxSize()
            .padding(20.dp),
        verticalArrangement = Arrangement.spacedBy(16.dp)
    ) {
        // AI Header Banner
        Card(
            modifier = Modifier.fillMaxWidth(),
            shape = RoundedCornerShape(20.dp),
            colors = CardDefaults.cardColors(containerColor = DarkSurface)
        ) {
            Box(
                modifier = Modifier
                    .background(
                        Brush.linearGradient(
                            listOf(PrimaryIndigo.copy(alpha = 0.3f), SecondaryViolet.copy(alpha = 0.1f))
                        )
                    )
                    .padding(20.dp)
            ) {
                Column {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Icon(Icons.Default.SmartToy, contentDescription = null, tint = AccentEmerald)
                        Spacer(modifier = Modifier.width(8.dp))
                        Text(
                            text = "AI GAMING COPILOT (VLM)",
                            fontSize = 18.sp,
                            fontWeight = FontWeight.ExtraBold,
                            color = TextWhite
                        )
                    }
                    Spacer(modifier = Modifier.height(8.dp))
                    Text(
                        text = "Tự động nhận diện bàn cờ, tự tìm nút bấm chiến thắng, tự động né bom trong mini-game Telegram và auto farm phó bản RPG.",
                        color = TextGray,
                        fontSize = 12.sp,
                        lineHeight = 17.sp
                    )
                }
            }
        }

        Text(
            text = "CHỌN NÃ BỘ SUY LUẬN AI",
            fontSize = 12.sp,
            fontWeight = FontWeight.Bold,
            color = TextGray
        )

        Card(
            modifier = Modifier.fillMaxWidth(),
            shape = RoundedCornerShape(14.dp),
            colors = CardDefaults.cardColors(containerColor = DarkSurface)
        ) {
            Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Column {
                        Text(text = "1. On-Device YOLOv11 + OCR", fontWeight = FontWeight.Bold, color = TextWhite, fontSize = 14.sp)
                        Text(text = "Tốc độ 15ms • Chạy Offline 100% • Miễn phí", color = AccentEmerald, fontSize = 11.sp)
                    }
                    RadioButton(
                        selected = selectedEngine == 0,
                        onClick = { selectedEngine = 0 }
                    )
                }

                Divider(color = DarkBorder)

                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Column {
                        Text(text = "2. Cloud Gemini 2.0 Flash VLM", fontWeight = FontWeight.Bold, color = TextWhite, fontSize = 14.sp)
                        Text(text = "Giải đố thế cờ phức tạp • Hạn mức 500 lượt/tháng", color = PrimaryIndigo, fontSize = 11.sp)
                    }
                    RadioButton(
                        selected = selectedEngine == 1,
                        onClick = { selectedEngine = 1 }
                    )
                }
            }
        }

        Spacer(modifier = Modifier.weight(1f))

        Button(
            onClick = onStartOverlay,
            modifier = Modifier
                .fillMaxWidth()
                .height(52.dp),
            shape = RoundedCornerShape(14.dp),
            colors = ButtonDefaults.buttonColors(containerColor = AccentEmerald)
        ) {
            Icon(Icons.Default.AutoAwesome, contentDescription = null)
            Spacer(modifier = Modifier.width(8.dp))
            Text("KÍCH HOẠT AI GAMING AGENT", fontWeight = FontWeight.Bold, color = DarkBackground)
        }
    }
}
