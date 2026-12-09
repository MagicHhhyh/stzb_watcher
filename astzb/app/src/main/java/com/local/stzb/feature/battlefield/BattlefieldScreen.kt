package com.local.stzb.feature.battlefield

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawing
import androidx.compose.foundation.layout.windowInsetsPadding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.layout.Row
import androidx.compose.material3.FilterChip
import com.local.stzb.domain.battlefield.EventCategory
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.LifecycleStartEffect
import com.local.stzb.core.ui.EmptyPanel
import com.local.stzb.core.ui.ErrorPanel
import com.local.stzb.core.ui.LoadState
import com.local.stzb.core.ui.LoadingPanel
import com.local.stzb.core.ui.GlassSurface
import com.local.stzb.core.ui.MacGlassHeader
import com.local.stzb.domain.battlefield.BattlefieldEvent

@Composable
fun BattlefieldScreen(
    state: BattlefieldUiState,
    onIntent: (BattlefieldIntent) -> Unit,
    onEventClick: (BattlefieldEvent) -> Unit,
    overlayRunning: Boolean = false,
    onToggleOverlay: () -> Unit = {},
    modifier: Modifier = Modifier,
) {
    LifecycleStartEffect(Unit) {
        onIntent(BattlefieldIntent.SetActive(true))
        onStopOrDispose { onIntent(BattlefieldIntent.SetActive(false)) }
    }

    Box(
        modifier = modifier.fillMaxSize().windowInsetsPadding(WindowInsets.safeDrawing),
        contentAlignment = Alignment.TopCenter,
    ) {
        when (val loadState = state.loadState) {
            LoadState.Loading -> BattlefieldStatePanel { LoadingPanel() }
            is LoadState.Empty -> BattlefieldStatePanel {
                EmptyPanel(
                    message = loadState.message,
                    actionLabel = loadState.actionLabel,
                    onAction = { onIntent(BattlefieldIntent.Refresh) },
                )
            }
            is LoadState.Error -> BattlefieldStatePanel {
                ErrorPanel(
                    message = loadState.message,
                    retryable = loadState.retryable,
                    onRetry = { onIntent(BattlefieldIntent.Refresh) },
                )
            }
            is LoadState.Content -> BattlefieldContent(
                snapshot = loadState.value,
                refreshing = loadState.refreshing,
                onIntent = onIntent,
                onEventClick = onEventClick,
                overlayRunning = overlayRunning,
                onToggleOverlay = onToggleOverlay,
            )
        }
    }
}

@Composable
private fun BattlefieldStatePanel(content: @Composable () -> Unit) {
    Column(Modifier.fillMaxSize().padding(horizontal = 16.dp, vertical = 20.dp)) {
        MacGlassHeader(title = "实时战场", subtitle = "战场动态与抓包状态")
        Box(Modifier.weight(1f).padding(top = 12.dp)) { content() }
    }
}

@Composable
private fun BattlefieldContent(
    snapshot: com.local.stzb.domain.battlefield.BattlefieldSnapshot,
    refreshing: Boolean,
    onIntent: (BattlefieldIntent) -> Unit,
    onEventClick: (BattlefieldEvent) -> Unit,
    overlayRunning: Boolean,
    onToggleOverlay: () -> Unit,
) {
    val listState = rememberLazyListState()
    var armyState by remember { mutableStateOf("") }
    val visibleEvents = filterBattlefieldArmyState(snapshot.events, armyState)
    Box(Modifier.fillMaxSize()) {
        LazyColumn(
            modifier = Modifier.fillMaxSize(),
            state = listState,
            contentPadding = PaddingValues(horizontal = 16.dp, vertical = 20.dp),
            verticalArrangement = Arrangement.spacedBy(16.dp),
        ) {
            item("header") { BattlefieldHeader(snapshot.capture, snapshot.paused, onIntent, overlayRunning, onToggleOverlay) }
            item("metrics") { BattlefieldMetricsGrid(snapshot.metrics) }
            item("filters") { EventCategoryFilters(snapshot.selectedCategories, onIntent) }
            item("army-state") {
                Row(Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                    FilterChip(selected = armyState.isBlank(), onClick = { armyState = "" }, label = { Text("全部部队状态") })
                    snapshot.events.filter { it.category == EventCategory.MARCH }.mapNotNull { it.teamContext?.stateText }
                        .filter(String::isNotBlank).distinct().sorted().forEach { option ->
                            FilterChip(selected = armyState == option, onClick = { armyState = if (armyState == option) "" else option }, label = { Text(option) })
                        }
                }
            }
            if (snapshot.bufferedEventCount > 0) {
                item("buffered") {
                    NewEventsButton(snapshot.bufferedEventCount, onClick = {
                        onIntent(BattlefieldIntent.ConsumeBufferedEvents)
                    })
                }
            }
            if (visibleEvents.isEmpty()) {
                item {
                    Text(
                        if (armyState.isNotBlank()) "没有匹配的部队，请切换部队状态或选择全部。"
                        else if (snapshot.capture.running) "尚未收到可显示的战场动态。请切回游戏打开或移动地图，等待完整地图数据；也请检查动态筛选是否隐藏了内容。"
                        else "抓包尚未运行。请在抓包启动台选择游戏并授权，然后在游戏打开地图。",
                        modifier = Modifier.fillMaxWidth().padding(16.dp),
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                }
            }
            items(visibleEvents, key = { it.id }) { event ->
                BattlefieldEventCard(event, onClick = { onEventClick(event) })
            }
        }
        if (refreshing) {
            LinearProgressIndicator(
                Modifier
                    .fillMaxWidth()
                    .align(Alignment.TopCenter)
                    .semantics { contentDescription = "正在刷新" },
            )
        }
    }
}

internal fun filterBattlefieldArmyState(events: List<BattlefieldEvent>, state: String): List<BattlefieldEvent> =
    if (state.isBlank()) events else events.filter { it.category == EventCategory.MARCH && it.teamContext?.stateText == state }
