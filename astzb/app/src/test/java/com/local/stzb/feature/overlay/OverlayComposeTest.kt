package com.local.stzb.feature.overlay

import android.app.Application
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.ui.Modifier
import androidx.compose.runtime.*
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.unit.dp
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import android.os.Looper
import android.view.View
import org.robolectric.Shadows.shadowOf
import androidx.compose.ui.test.*
import androidx.compose.ui.test.junit4.createEmptyComposeRule
import com.local.stzb.core.designsystem.AstzbTheme
import org.junit.Assert.*
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.Robolectric
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode

@RunWith(RobolectricTestRunner::class)
@Config(sdk = [33], application = Application::class, qualifiers = "w390dp-h844dp")
@GraphicsMode(GraphicsMode.Mode.NATIVE)
class OverlayComposeTest {
    @get:Rule val compose = createEmptyComposeRule()
    @GraphicsMode(GraphicsMode.Mode.LEGACY)
    @Test fun cornerDragChangesPanelBoundsAndCollapseKeepsSelectedSize() {
        val controller = Robolectric.buildActivity(ComponentActivity::class.java).setup().visible()
        try {
            val density = controller.get().resources.displayMetrics.density
            val selectedSize = mutableStateOf(OverlayPanelSize(292f, 340f))
            fun settleResize() {
                repeat(3) {
                    compose.mainClock.advanceTimeBy(100)
                    shadowOf(Looper.getMainLooper()).idle()
                    val decor = controller.get().window.decorView
                    decor.measure(View.MeasureSpec.makeMeasureSpec(decor.width, View.MeasureSpec.EXACTLY),
                        View.MeasureSpec.makeMeasureSpec(decor.height, View.MeasureSpec.EXACTLY))
                    decor.layout(0, 0, decor.measuredWidth, decor.measuredHeight)
                }
            }
            controller.get().setContent { AstzbTheme { Box(Modifier.fillMaxSize()) {
                var size by selectedSize
                var collapsed by remember { mutableStateOf(false) }
                BattlefieldOverlayContent(OverlayMonitorState(), collapsed, { collapsed = true }, { collapsed = false }, {}, Modifier,
                    panelWidth = size.widthDp.dp, panelHeight = size.heightDp.dp,
                    onResizeBy = { x, y -> size = clampOverlayPanel(OverlayPanelSize(size.widthDp + x / density, size.heightDp + y / density), 390f, 844f) })
            } } }
            val initial = compose.onNodeWithTag("overlay-panel").fetchSemanticsNode().boundsInRoot
            compose.mainClock.autoAdvance = false
            compose.onNodeWithTag("overlay-resize-handle").performTouchInput {
                down(center); moveBy(Offset(70 * density, 80 * density)); up()
            }
            settleResize()
            assertTrue("手势结果：${selectedSize.value}", selectedSize.value.widthDp > 292f)
            val enlarged = compose.onNodeWithTag("overlay-panel").fetchSemanticsNode().boundsInRoot
            assertTrue("$initial → $enlarged", enlarged.width > initial.width)
            assertTrue("$initial → $enlarged", enlarged.height > initial.height)
            compose.onNodeWithContentDescription("折叠悬浮窗").performClick()
            settleResize()
            compose.onNodeWithTag("overlay-resize-handle").assertDoesNotExist()
            compose.onNodeWithContentDescription("展开悬浮窗").performClick()
            settleResize()
            assertEquals(enlarged, compose.onNodeWithTag("overlay-panel").fetchSemanticsNode().boundsInRoot)
        } finally { controller.pause().stop().destroy() }
    }
    @Test fun realComposeLayoutSupportsCombinedSearchAndDisplaysSkillsInCompactBounds() {
        val controller = Robolectric.buildActivity(ComponentActivity::class.java).setup().visible()
        try {
            var editing = false
            val teams = listOf(
                OverlayTeam(1, "玩家甲", "驻守", listOf(OverlayHero("刘备", 1, listOf("战必断金 Lv.10"), "大营")), "10,20", null, 1, null, "盟甲"),
                OverlayTeam(2, "玩家乙", "行军", listOf(OverlayHero("太史慈", 1, listOf("先驱突击"), "大营")), "10,20", null, 1, null, "盟乙"),
            )
            controller.get().setContent { AstzbTheme {
                BattlefieldOverlayContent(OverlayMonitorState(teams, true), false, {}, {}, {}, Modifier,
                    onSearchModeChange = { editing = it })
            } }
            compose.onNodeWithContentDescription("搜索与同盟筛选").performClick()
            assertTrue(editing)
            compose.onNodeWithText("部队状态：全部 ▾").performClick()
            compose.onNodeWithText("仅驻守").performClick()
            compose.onNodeWithTag("overlay-team-1").assertIsDisplayed()
            compose.onNodeWithTag("overlay-team-2").assertDoesNotExist()
            compose.onNodeWithText("部队状态：驻守 ▾").performClick()
            compose.onNodeWithText("全部状态").performClick()
            compose.onAllNodes(hasSetTextAction())[0].performTextInput("玩家甲")
            compose.onAllNodes(hasSetTextAction())[1].performTextInput("刘备")
            compose.onAllNodesWithText("盟甲", useUnmergedTree = true).onFirst().performClick()
            compose.onNodeWithTag("overlay-team-1").assertIsDisplayed()
            compose.onNodeWithTag("overlay-team-2").assertDoesNotExist()
            compose.onNodeWithText("战必断金 Lv.10").assertIsDisplayed()
            val bounds = compose.onNodeWithTag("overlay-panel").fetchSemanticsNode().boundsInRoot
            val density = controller.get().resources.displayMetrics.density
            assertTrue(bounds.width <= 293 * density)
            assertTrue(bounds.height <= 341 * density)
            compose.onNodeWithText("完成").performClick()
            assertFalse(editing)
            compose.onNodeWithContentDescription("搜索与同盟筛选").performClick()
            compose.onNodeWithText("到达时间：不限").performClick()
            compose.onNodeWithText("最少剩余秒").performTextInput("120")
            compose.onNodeWithText("最多剩余秒").performTextInput("30")
            compose.onNodeWithText("应用区间").assertIsNotEnabled()
            compose.onNodeWithText("最少剩余秒").performTextReplacement("30")
            compose.onNodeWithText("最多剩余秒").performTextReplacement("120")
            compose.onNodeWithText("应用区间").performClick()
            compose.onNodeWithText("剩余 30～120 秒").assertIsDisplayed()
            compose.onNodeWithTag("overlay-team-1").assertDoesNotExist()
            compose.onNodeWithText("剩余 30～120 秒").performClick()
            compose.onNodeWithText("不限").performClick()
            compose.onNodeWithTag("overlay-team-1").assertIsDisplayed()
        } finally { controller.pause().stop().destroy() }
    }
}
