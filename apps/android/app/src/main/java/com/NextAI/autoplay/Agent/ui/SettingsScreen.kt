package com.NextAI.autoplay.Agent.ui

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.NextAI.autoplay.Agent.ui.theme.*

@Composable
fun SettingsScreen() {
    var antiDetectionJitter by remember { mutableStateOf(true) }
    var soundFeedback by remember { mutableStateOf(false) }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .padding(20.dp),
        verticalArrangement = Arrangement.spacedBy(16.dp)
    ) {
        Text(
            text = "CÀI ĐẶT HỆ THỐNG",
            fontSize = 18.sp,
            fontWeight = FontWeight.Bold,
            color = TextWhite
        )

        Card(
            modifier = Modifier.fillMaxWidth(),
            shape = RoundedCornerShape(16.dp),
            colors = CardDefaults.cardColors(containerColor = DarkSurface)
        ) {
            Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(14.dp)) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Column(modifier = Modifier.weight(1f)) {
                        Text(text = "Chống Ban Game (Bézier Jitter)", fontWeight = FontWeight.Bold, color = TextWhite, fontSize = 14.sp)
                        Text(text = "Tạo độ lệch ngẫu nhiên ±5px và đường vuốt cong tự nhiên", color = TextGray, fontSize = 11.sp)
                    }
                    Switch(
                        checked = antiDetectionJitter,
                        onCheckedChange = { antiDetectionJitter = it }
                    )
                }

                Divider(color = DarkBorder)

                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Column(modifier = Modifier.weight(1f)) {
                        Text(text = "Âm Thanh & Rung Phản Hồi", fontWeight = FontWeight.Bold, color = TextWhite, fontSize = 14.sp)
                        Text(text = "Phát âm thanh nhẹ khi thực hiện điểm chạm", color = TextGray, fontSize = 11.sp)
                    }
                    Switch(
                        checked = soundFeedback,
                        onCheckedChange = { soundFeedback = it }
                    )
                }
            }
        }

        Card(
            modifier = Modifier.fillMaxWidth(),
            shape = RoundedCornerShape(16.dp),
            colors = CardDefaults.cardColors(containerColor = DarkSurface)
        ) {
            Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                Text(text = "Cloud Control Plane", fontWeight = FontWeight.Bold, color = TextWhite, fontSize = 14.sp)
                Text(text = "Server API: http://localhost:6000/api/v1", color = PrimaryIndigo, fontSize = 12.sp)
                Text(text = "Package: com.NextAI.autoplay.Agent", color = TextGray, fontSize = 11.sp)
            }
        }
    }
}
