package com.local.stzb.feature.companion

import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.ui.text.input.KeyboardType
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

@Composable
fun CompanionScreen(state: CompanionUiState, model: CompanionViewModel, localProfile: String, onBack: () -> Unit) {
    Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(20.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        TextButton(onClick = onBack) { Text("← 返回工具") }
        Text("PC / 手机互联", style = MaterialTheme.typography.headlineSmall)
        Text("同一局域网内双向同步完整战报。电脑需运行更新后的 PC 服务。")
        Text("当前手机档案：$localProfile")
        val session = state.session
        if (session == null) {
            Text("先在电脑打开 http://127.0.0.1:8080/companion，选好数据库并生成配对码。")
            OutlinedTextField(state.address, model::address, label = { Text("电脑 IP 或地址") }, placeholder = { Text("192.168.1.10") },
                supportingText = { Text("只填 IP 即可，自动使用 http 和 8080 端口；也可粘贴完整地址") },
                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Uri),
                singleLine = true, enabled = !state.busy, modifier = Modifier.fillMaxWidth())
            OutlinedTextField(state.code, model::code, label = { Text("6位配对码") }, singleLine = true, enabled = !state.busy, modifier = Modifier.fillMaxWidth())
            Text("请确认手机档案和 PC 数据库属于同一区服。配对后不会自动跟随 PC 切库。", color = MaterialTheme.colorScheme.error)
            Button(onClick = model::pair, enabled = !state.busy && state.code.length == 6 && state.address.isNotBlank()) { Text("确认区服并配对") }
        } else {
            ElevatedCard(Modifier.fillMaxWidth()) {
                Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                    Text("电脑：${session.address}")
                    Text("PC 数据库：${session.database}")
                    Text("手机数据库：${session.localDatabase}")
                    Text("最近同步：${if (session.lastSyncAt > 0) SimpleDateFormat("MM-dd HH:mm:ss", Locale.CHINA).format(Date(session.lastSyncAt)) else "尚未同步"}")
                }
            }
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                Text("助手在前台时每30秒自动同步", modifier = Modifier.weight(1f))
                Switch(checked = state.autoSync, onCheckedChange = model::auto)
            }
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                Button(onClick = model::synchronize, enabled = !state.busy) { Text("立即同步") }
                OutlinedButton(onClick = model::disconnect) { Text("断开连接") }
            }
        }
        if (state.busy) LinearProgressIndicator(Modifier.fillMaxWidth())
        Text(state.message)
        Text("本次下载 ${state.downloaded} 条 · 上传 ${state.uploaded} 条（包含去重确认）")
        Text("断网不丢本地数据，重连后按进度继续。不共享账号密码、日志或实时地图；不覆盖整个数据库。", style = MaterialTheme.typography.bodySmall)
    }
}
