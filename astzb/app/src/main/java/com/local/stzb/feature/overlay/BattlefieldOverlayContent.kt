package com.local.stzb.feature.overlay

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.Close
import androidx.compose.material.icons.outlined.Remove
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.rememberScrollState
import androidx.compose.material.icons.outlined.FilterList
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import java.time.Instant
import java.time.ZoneId
import java.time.format.DateTimeFormatter
import java.util.Locale
import com.local.stzb.feature.battlefield.ArrivalWindowEditor
import com.local.stzb.feature.battlefield.arrivalFilterClock
import androidx.compose.foundation.gestures.awaitEachGesture
import androidx.compose.foundation.gestures.awaitFirstDown
import androidx.compose.foundation.gestures.drag
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.input.pointer.positionChange

@Composable
fun BattlefieldOverlayContent(
    state: OverlayMonitorState,
    collapsed: Boolean,
    onCollapse: () -> Unit,
    onExpand: () -> Unit,
    onClose: () -> Unit,
    dragHandleModifier: Modifier,
    panelWidth: Dp = 292.dp,
    panelHeight: Dp = 340.dp,
    onSearchModeChange: (Boolean) -> Unit = {},
    onResizeBy: (Float, Float) -> Unit = { _, _ -> },
    onResizeFinished: () -> Unit = {},
) {
    var filters by remember { mutableStateOf(OverlayFilters()) }
    var editing by remember { mutableStateOf(false) }
    var stateMenu by remember { mutableStateOf(false) }
    var editingTime by remember { mutableStateOf(false) }
    val focus = LocalFocusManager.current
    val now = arrivalFilterClock(filters.arrival.active)
    val teams = filterOverlayTeams(state.teams, filters, now)
    fun finishEditing() { editing = false; stateMenu = false; focus.clearFocus(); onSearchModeChange(false) }
    if (collapsed) {
        Surface(
            modifier = dragHandleModifier.size(48.dp).semantics { contentDescription = "展开悬浮窗" }.clickable(onClickLabel = "展开悬浮窗", onClick = onExpand),
            shape = RoundedCornerShape(16.dp), color = Color(0xE6111827), shadowElevation = 6.dp,
        ) {
            Column(Modifier.fillMaxSize(), Arrangement.Center, Alignment.CenterHorizontally) {
                Text("战场", color = Color.White, fontSize = 11.sp, lineHeight = 14.sp)
                Text("${teams.size}", color = Color(0xFFC4B5FD), fontSize = 12.sp, lineHeight = 15.sp)
            }
        }
        return
    }
    Surface(
        modifier = Modifier.width(panelWidth).height(panelHeight).testTag("overlay-panel").pointerInput(Unit) {
            // 手势坐标以窗口左上角为原点，不能绑定到随缩放移动的手柄上。
            awaitEachGesture {
                val down = awaitFirstDown(requireUnconsumed = false)
                val handle = 28.dp.toPx()
                if (down.position.x < size.width - handle || down.position.y < size.height - handle) return@awaitEachGesture
                down.consume()
                drag(down.id) { change ->
                    val amount = change.positionChange()
                    change.consume()
                    onResizeBy(amount.x, amount.y)
                }
                onResizeFinished()
            }
        }, shape = RoundedCornerShape(14.dp),
        color = Color(0xEB141D2F), shadowElevation = 6.dp,
    ) {
        Box {
        Column(Modifier.fillMaxSize().padding(8.dp), verticalArrangement = Arrangement.spacedBy(5.dp)) {
            Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                Column(dragHandleModifier.weight(1f)) {
                    Text("战场队伍", color = Color.White, fontSize = 13.sp, lineHeight = 16.sp, fontWeight = FontWeight.Bold)
                    Text("${teams.size}/${state.teams.size} 支 · ${if (state.captureRunning) "更新中" else "已暂停"}", color = Color(0xFF94A3B8), fontSize = 10.sp, lineHeight = 13.sp)
                }
                IconButton(onClick = { editing = !editing; focus.clearFocus(); onSearchModeChange(editing) }, modifier = Modifier.size(34.dp)) {
                    Icon(Icons.Outlined.FilterList, "搜索与同盟筛选", tint = if (editing || filters != OverlayFilters()) Color(0xFF67E8F9) else Color.White, modifier = Modifier.size(18.dp))
                }
                IconButton(onClick = { finishEditing(); onCollapse() }, modifier = Modifier.size(34.dp)) { Icon(Icons.Outlined.Remove, "折叠悬浮窗", tint = Color.White, modifier = Modifier.size(18.dp)) }
                IconButton(onClick = onClose, modifier = Modifier.size(34.dp)) { Icon(Icons.Outlined.Close, "关闭悬浮窗", tint = Color.White, modifier = Modifier.size(18.dp)) }
            }
            if (editing) {
                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                    Text(if (editingTime) "← 其他筛选" else filters.arrival.label, color = Color(0xFF67E8F9),
                        fontSize = 11.sp, modifier = Modifier.clickable { editingTime = !editingTime })
                    if (editingTime) Text("完成", color = Color(0xFF67E8F9), modifier = Modifier.clickable { finishEditing() })
                }
                if (editingTime) {
                    ArrivalWindowEditor(filters.arrival) { filters = filters.copy(arrival = it); editingTime = false }
                } else {
                Row(horizontalArrangement = Arrangement.spacedBy(4.dp)) {
                    OutlinedTextField(filters.player, { filters = filters.copy(player = it) }, label = { Text("玩家名", fontSize = 11.sp, lineHeight = 14.sp) },
                        modifier = Modifier.weight(1f), singleLine = true, textStyle = LocalTextStyle.current.copy(fontSize = 12.sp, lineHeight = 15.sp))
                    OutlinedTextField(filters.hero, { filters = filters.copy(hero = it) }, label = { Text("武将 / 战法", fontSize = 11.sp, lineHeight = 14.sp) },
                        modifier = Modifier.weight(1f), singleLine = true, textStyle = LocalTextStyle.current.copy(fontSize = 12.sp, lineHeight = 15.sp))
                }
                Row(Modifier.horizontalScroll(rememberScrollState()), horizontalArrangement = Arrangement.spacedBy(4.dp)) {
                    FilterChip(selected = filters.union.isBlank(), onClick = { filters = filters.copy(union = "") }, label = { Text("全部同盟", fontSize = 11.sp, lineHeight = 14.sp) })
                    state.teams.map { it.unionName }.filter { it.isNotBlank() }.distinct().sorted().forEach { union ->
                        FilterChip(selected = filters.union == union, onClick = { filters = filters.copy(union = if (filters.union == union) "" else union) }, label = { Text(union, fontSize = 11.sp, lineHeight = 14.sp) })
                    }
                }
                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                    Box {
                        Text("部队状态：${filters.armyState.ifBlank { "全部" }} ▾", color = Color(0xFF67E8F9),
                            fontSize = 11.sp, lineHeight = 14.sp, modifier = Modifier.clickable { stateMenu = true }.padding(vertical = 3.dp))
                        DropdownMenu(expanded = stateMenu, onDismissRequest = { stateMenu = false }) {
                            DropdownMenuItem(text = { Text("全部状态") }, onClick = { filters = filters.copy(armyState = ""); stateMenu = false })
                            state.teams.map { it.stateText }.filter(String::isNotBlank).distinct().sorted().forEach { option ->
                                DropdownMenuItem(text = { Text("仅$option") }, onClick = { filters = filters.copy(armyState = option); stateMenu = false })
                            }
                        }
                    }
                    Text("完成", color = Color(0xFF67E8F9), modifier = Modifier.clickable { finishEditing() }.padding(horizontal = 12.dp))
                }
                }
            }
            if (teams.isEmpty()) {
                Text(if (state.teams.isEmpty()) "等待战场队伍数据" else "没有匹配队伍，请调整筛选", color = Color(0xFFCBD5E1), fontSize = 12.sp, lineHeight = 15.sp, modifier = Modifier.padding(8.dp))
                if (filters != OverlayFilters()) Text("清除筛选", color = Color(0xFF67E8F9), modifier = Modifier.clickable { filters = OverlayFilters() })
            } else LazyColumn(Modifier.weight(1f), contentPadding = PaddingValues(bottom = 24.dp), verticalArrangement = Arrangement.spacedBy(5.dp)) {
                items(teams, key = { it.identity.ifBlank { "${it.teamId}:${it.playerName}" } }) { team -> OverlayTeamRow(team) }
            }
            state.error?.let { Text(it, color = Color(0xFFFCA5A5), fontSize = 10.sp, lineHeight = 13.sp, maxLines = 2) }
        }
        Box(Modifier.align(Alignment.BottomEnd).size(28.dp).testTag("overlay-resize-handle")
            .semantics { contentDescription = "拖动调整悬浮窗大小" }
            , contentAlignment = Alignment.Center) {
            Text("◢", color = Color(0xFF67E8F9), fontSize = 18.sp)
        }
        }
    }
}

@Composable private fun OverlayTeamRow(team: OverlayTeam) {
    Column(Modifier.fillMaxWidth().testTag("overlay-team-${team.teamId}").background(Color(0x18FFFFFF), RoundedCornerShape(9.dp)).padding(7.dp), verticalArrangement = Arrangement.spacedBy(3.dp)) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Text(team.playerName, color = Color.White, fontWeight = FontWeight.Bold, maxLines = 1, overflow = TextOverflow.Ellipsis, fontSize = 12.sp, lineHeight = 15.sp, modifier = Modifier.weight(1f))
            Text(team.stateText, color = Color(0xFFC4B5FD), fontSize = 10.sp, lineHeight = 13.sp)
        }
        Text(team.unionName.ifBlank { "同盟未知" } + if (team.heroes.isNotEmpty()) " · 历史战报阵容" else "", color = Color(0xFF94A3B8), fontSize = 10.sp, lineHeight = 13.sp, maxLines = 1)
        if (team.heroes.isEmpty()) Text("武将与战法未匹配到战报", color = Color(0xFFCBD5E1), fontSize = 11.sp, lineHeight = 14.sp)
        team.heroes.forEach { hero ->
            Row(horizontalArrangement = Arrangement.spacedBy(5.dp)) {
                Text("${hero.position} ${hero.name} ${hero.advance}红", color = Color.White, fontSize = 11.sp, lineHeight = 14.sp, modifier = Modifier.widthIn(max = 112.dp))
                Text(hero.skills.joinToString(" · ").ifBlank { "战法未记录" }, color = Color(0xFF9DDBE8), fontSize = 10.sp, lineHeight = 13.sp, modifier = Modifier.weight(1f))
            }
        }
        Text("目的地 ${team.destination.ifBlank { "--" }} · ${team.arrivalAt?.let { "到达 ${formatOverlayTime(it)}" } ?: "更新 ${formatOverlayTime(team.updatedAt)}"}", color = Color(0xFFCBD5E1), fontSize = 10.sp, lineHeight = 13.sp)
        team.winRate?.let { Text("历史胜率 ${"%.1f".format(Locale.US, it)}%", color = Color(0xFFFBBF24), fontSize = 10.sp, lineHeight = 13.sp) }
    }
}

private val overlayTimeFormatter = DateTimeFormatter.ofPattern("HH:mm:ss", Locale.CHINA)
private fun formatOverlayTime(epoch: Long) = Instant.ofEpochSecond(epoch).atZone(ZoneId.systemDefault()).format(overlayTimeFormatter)
