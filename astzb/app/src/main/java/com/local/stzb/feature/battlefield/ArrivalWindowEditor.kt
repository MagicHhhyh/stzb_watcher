package com.local.stzb.feature.battlefield

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import com.local.stzb.domain.battlefield.ArrivalWindow
import kotlinx.coroutines.delay

@Composable
fun arrivalFilterClock(active: Boolean): Long {
    val now by produceState(System.currentTimeMillis() / 1000, active) {
        do { value = System.currentTimeMillis() / 1000; if (active) delay(1000) } while (active)
    }
    return now
}

@Composable
fun ArrivalWindowEditor(window: ArrivalWindow, onApply: (ArrivalWindow) -> Unit) {
    var minimum by remember(window) { mutableStateOf(window.minSeconds?.toString().orEmpty()) }
    var maximum by remember(window) { mutableStateOf(window.maxSeconds?.toString().orEmpty()) }
    val low = minimum.toLongOrNull()
    val high = maximum.toLongOrNull()
    val invalid = (minimum.isNotBlank() && low == null) || (maximum.isNotBlank() && high == null) ||
        (low != null && high != null && low > high)
    Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
        Row(horizontalArrangement = Arrangement.spacedBy(4.dp)) {
            OutlinedTextField(minimum, { minimum = it.filter(Char::isDigit) }, label = { Text("最少剩余秒") },
                singleLine = true, keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number), modifier = Modifier.weight(1f))
            OutlinedTextField(maximum, { maximum = it.filter(Char::isDigit) }, label = { Text("最多剩余秒") },
                singleLine = true, keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number), modifier = Modifier.weight(1f))
        }
        if (invalid) Text("下限不能大于上限，秒数不能超出范围", color = MaterialTheme.colorScheme.error, style = MaterialTheme.typography.bodySmall)
        Row(horizontalArrangement = Arrangement.spacedBy(4.dp)) {
            TextButton(onClick = { onApply(ArrivalWindow()) }) { Text("不限") }
            TextButton(onClick = { onApply(ArrivalWindow(0, 60)) }) { Text("60秒内") }
            TextButton(onClick = { onApply(ArrivalWindow(low, high)) }, enabled = !invalid) { Text("应用区间") }
        }
    }
}
