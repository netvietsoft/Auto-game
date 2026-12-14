package com.NextAI.autoplay.Agent.ui

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Add
import androidx.compose.material.icons.filled.PlayArrow
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.NextAI.autoplay.Agent.ui.theme.*

@Composable
fun MultiTargetScreen(onStartOverlay: () -> Unit) {
    val sampleConfigs = listOf(
        "Genshin Auto Domain Farm (3 điểm)",
        "Telegram Blum Coin Tapper (2 điểm)",
        "Candy Crush 5-Combo Solver (1 đường vuốt)",
        "Cấu hình tùy chỉnh #1"
    )

    Column(
        modifier = Modifier
            .fillMaxSize()
            .padding(20.dp),
        verticalArrangement = Arrangement.spacedBy(16.dp)
    ) {
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically
        ) {
            Column {
                Text(
                    text = "ĐA ĐIỂM CHẠM & VUỐT (MULTI-TARGET)",
                    fontSize = 17.sp,
                    fontWeight = FontWeight.Bold,
                    color = TextWhite
                )
                Text(
                    text = "Quản lý kịch bản nhiều điểm chạm và cử chỉ vuốt phức tạp.",
                    fontSize = 12.sp,
                    color = TextGray
                )
            }
        }

        LazyColumn(
            modifier = Modifier.weight(1f),
            verticalArrangement = Arrangement.spacedBy(10.dp)
        ) {
            items(sampleConfigs) { name ->
                Card(
                    modifier = Modifier.fillMaxWidth(),
                    shape = RoundedCornerShape(14.dp),
                    colors = CardDefaults.cardColors(containerColor = DarkSurface)
                ) {
                    Row(
                        modifier = Modifier
                            .fillMaxWidth()
                            .padding(16.dp),
                        horizontalArrangement = Arrangement.SpaceBetween,
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        Column {
                            Text(text = name, fontWeight = FontWeight.Bold, color = TextWhite, fontSize = 14.sp)
                            Text(text = "Độ trễ: 300ms • Anti-detection: Bật", color = TextGray, fontSize = 11.sp)
                        }
                        IconButton(
                            onClick = onStartOverlay,
                            colors = IconButtonDefaults.iconButtonColors(containerColor = PrimaryIndigo)
                        ) {
                            Icon(Icons.Default.PlayArrow, contentDescription = "Chạy", tint = TextWhite)
                        }
                    }
                }
            }
        }

        Button(
            onClick = onStartOverlay,
            modifier = Modifier
                .fillMaxWidth()
                .height(52.dp),
            shape = RoundedCornerShape(14.dp),
            colors = ButtonDefaults.buttonColors(containerColor = PrimaryIndigo)
        ) {
            Icon(Icons.Default.Add, contentDescription = null)
            Spacer(modifier = Modifier.width(6.dp))
            Text("TẠO KỊCH BẢN ĐA ĐIỂM MỚI", fontWeight = FontWeight.Bold)
        }
    }
}
