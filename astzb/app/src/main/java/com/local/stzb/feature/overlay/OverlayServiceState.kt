package com.local.stzb.feature.overlay

import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow

object OverlayServiceState {
    private val mutableRunning = MutableStateFlow(false)
    val running = mutableRunning.asStateFlow()
    fun setRunning(value: Boolean) { mutableRunning.value = value }
}

data class OverlayPosition(val x: Int, val y: Int)
data class OverlaySize(val width: Int, val height: Int)

data class OverlayPanelSize(val widthDp: Float, val heightDp: Float)
fun clampOverlayPanel(size: OverlayPanelSize, screenWidthDp: Float, screenHeightDp: Float): OverlayPanelSize {
    val maxWidth = (screenWidthDp - 16).coerceAtLeast(1f)
    val maxHeight = (screenHeightDp - 32).coerceAtLeast(1f)
    return OverlayPanelSize(size.widthDp.coerceIn(minOf(260f, maxWidth), maxWidth),
        size.heightDp.coerceIn(minOf(300f, maxHeight), maxHeight))
}
fun compactOverlayPanel(screenWidthDp: Float, screenHeightDp: Float) = OverlayPanelSize(
    (screenWidthDp - 16).coerceAtLeast(1f).coerceAtMost(292f),
    (screenHeightDp - 32).coerceAtLeast(1f).coerceAtMost(340f),
)

fun clampOverlayPosition(x: Int, y: Int, window: OverlaySize, screen: OverlaySize) = OverlayPosition(
    x.coerceIn(0, (screen.width - window.width).coerceAtLeast(0)),
    y.coerceIn(0, (screen.height - window.height).coerceAtLeast(0)),
)
