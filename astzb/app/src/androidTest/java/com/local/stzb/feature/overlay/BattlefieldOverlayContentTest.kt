package com.local.stzb.feature.overlay

import androidx.activity.ComponentActivity
import androidx.compose.ui.Modifier
import androidx.compose.ui.test.*
import androidx.compose.ui.test.junit4.createAndroidComposeRule
import androidx.compose.ui.test.onNodeWithContentDescription
import androidx.compose.ui.test.onNodeWithText
import com.local.stzb.core.designsystem.AstzbTheme
import org.junit.Rule
import org.junit.Test

class BattlefieldOverlayContentTest {
    @get:Rule val rule = createAndroidComposeRule<ComponentActivity>()

    @Test fun expandedContentShowsCompactTeamInformationAndControls() {
        val team = OverlayTeam(1, "青山丨晚安", "驻守", listOf(OverlayHero("太史慈", 5, listOf("先驱突击 Lv.10")), OverlayHero("吕蒙", 4), OverlayHero("陆抗", 0)), "24,540", null, 1_700_000_000, 66.7, "测试盟")
        rule.setContent { AstzbTheme { BattlefieldOverlayContent(OverlayMonitorState(listOf(team), true), false, {}, {}, {}, Modifier) } }
        listOf("战场队伍", "青山丨晚安", "驻守", "太史慈 5红", "先驱突击", "测试盟", "目的地 24,540", "胜率 66.7%").forEach {
            rule.onNodeWithText(it, substring = true).assertIsDisplayed()
        }
        rule.onNodeWithContentDescription("折叠悬浮窗").assertIsDisplayed()
        rule.onNodeWithContentDescription("关闭悬浮窗").assertIsDisplayed()
    }

    @Test fun playerHeroAndUnionFiltersWorkTogetherAndPanelIsBounded() {
        val teams = listOf(
            OverlayTeam(1, "玩家甲", "驻守", listOf(OverlayHero("刘备", 1, listOf("战必断金"))), "10,20", null, 1, null, "盟甲"),
            OverlayTeam(2, "玩家乙", "行军", listOf(OverlayHero("太史慈", 1)), "10,20", null, 1, null, "盟乙"),
        )
        rule.setContent { AstzbTheme { BattlefieldOverlayContent(OverlayMonitorState(teams, true), false, {}, {}, {}, Modifier) } }
        rule.onNodeWithContentDescription("搜索与同盟筛选").performClick()
        rule.onAllNodes(hasSetTextAction())[0].performTextInput("玩家甲")
        rule.onAllNodes(hasSetTextAction())[1].performTextInput("刘备")
        rule.onAllNodesWithText("盟甲", useUnmergedTree = true).onFirst().performClick()
        rule.onNodeWithTag("overlay-team-1").assertIsDisplayed()
        rule.onNodeWithTag("overlay-team-2").assertDoesNotExist()
        rule.onNodeWithText("战必断金", substring = true).assertIsDisplayed()
        val bounds = rule.onNodeWithTag("overlay-panel").fetchSemanticsNode().boundsInRoot
        rule.runOnIdle {
            val density = rule.activity.resources.displayMetrics.density
            org.junit.Assert.assertTrue(bounds.width <= 293 * density)
            org.junit.Assert.assertTrue(bounds.height <= 341 * density)
        }
    }

    @Test fun collapsedContentShowsBallAndTeamCount() {
        rule.setContent { AstzbTheme { BattlefieldOverlayContent(OverlayMonitorState(listOf(OverlayTeam(1,"甲","行军", emptyList(),"",null,0,null))), true, {}, {}, {}, Modifier) } }
        rule.onNodeWithText("战场").assertIsDisplayed()
        rule.onNodeWithText("1").assertIsDisplayed()
        rule.onNodeWithContentDescription("展开悬浮窗").assertIsDisplayed()
    }
}
