package com.local.stzb.feature.overlay

import android.app.Application
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.ui.Modifier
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
