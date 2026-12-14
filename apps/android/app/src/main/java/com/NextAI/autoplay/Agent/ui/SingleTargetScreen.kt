package com.NextAI.autoplay.Agent.ui

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.NextAI.autoplay.Agent.ui.theme.*

@Composable
fun SingleTargetScreen(onStartOverlay: () -> Unit) {
    var clickIntervalMs by remember { mutableStateOf("100") }
    var stopCondition by remember { mutableStateOf(0) } // 0: Infinite, 1: Time, 2: Cycles

    Column(
        modifier = Modifier
            .fillMaxSize()
            .padding(20.dp),
        verticalArrangement = Arrangement.spacedBy(16.dp)
    ) {
        Text(
            text = "CHẾ ĐỘ ĐƠN ĐIỂM CHẠM (SINGLE-TARGET)",
            fontSize = 18.sp,
            fontWeight = FontWeight.Bold,
            color = TextWhite
        )
        Text(
            text = "Tự động nhấp liên tục vào 1 vị trí cố định với tần số cao.",
            fontSize = 13.sp,
            color = TextGray
        )

        Card(
            modifier = Modifier.fillMaxWidth(),
            shape = RoundedCornerShape(16.dp),
            colors = CardDefaults.cardColors(containerColor = DarkSurface)
        ) {
            Column(modifier = Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
                Text(text = "Khoảng cách giữa các lần click (ms):", color = TextWhite, fontSize = 13.sp)
                OutlinedTextField(
                    value = clickIntervalMs,
                    onValueChange = { clickIntervalMs = it },
                    modifier = Modifier.fillMaxWidth(),
                    singleLine = true
                )

                Text(text = "Điều kiện dừng:", color = TextWhite, fontSize = 13.sp)
                Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                    FilterChip(
                        selected = stopCondition == 0,
                        onClick = { stopCondition = 0 },
                        label = { Text("Vô hạn") }
                    )
                    FilterChip(
                        selected = stopCondition == 1,
                        onClick = { stopCondition = 1 },
                        label = { Text("Theo thời gian") }
                    )
                    FilterChip(
                        selected = stopCondition == 2,
                        onClick = { stopCondition = 2 },
                        label = { Text("Theo số vòng") }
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
            colors = ButtonDefaults.buttonColors(containerColor = PrimaryIndigo)
        ) {
            Text("BẬT CHẾ ĐỘ ĐƠN", fontWeight = FontWeight.Bold)
        }
    }
}
