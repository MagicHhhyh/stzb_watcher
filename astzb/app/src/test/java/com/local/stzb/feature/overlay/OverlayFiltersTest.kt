package com.local.stzb.feature.overlay

import com.local.stzb.domain.battlefield.*
import org.junit.Assert.*
import org.junit.Test

class OverlayFiltersTest {
    @Test fun currentModeSearchIsNotLimitedToLatestOneHundredAndRemovedTeamsDisappear() {
        val events = (1..250).map { index -> BattlefieldEvent("march:$index", index.toLong(), EventCategory.MARCH,
            EventPriority.NORMAL, "玩家$index · 盟", "", target = EventTarget.Team(index)) }
        val snapshot = BattlefieldSnapshot(CaptureStatus(true, "", 1), BattlefieldMetrics(250, 0, 0, 0), events)
        val store = OverlayTeamStore()
        assertEquals(250, store.acceptCurrent(snapshot).teams.size)
        assertEquals(listOf(250), filterOverlayTeams(store.state.value.teams, OverlayFilters(player = "玩家250")).map { it.teamId })
        assertTrue(store.acceptCurrent(snapshot.copy(events = emptyList())).teams.isEmpty())
    }
    @Test fun panelShrinksForPortraitLandscapeAndSmallWindows() {
        assertEquals(OverlayPanelSize(292f, 340f), compactOverlayPanel(390f, 844f))
        assertEquals(OverlayPanelSize(292f, 328f), compactOverlayPanel(844f, 360f))
        assertEquals(OverlayPanelSize(264f, 268f), compactOverlayPanel(280f, 300f))
    }
    private val teams = listOf(
        OverlayTeam(1, "青山丨晚安", "行军", listOf(OverlayHero("太史慈", 1, listOf("先驱突击 Lv.10", "长兵方阵 Lv.10"))), "10,20", null, 1, null, "盟甲"),
        OverlayTeam(2, "青山丨晨风", "驻守", listOf(OverlayHero("刘备", 0, listOf("战必断金 Lv.10"))), "10,20", null, 1, null, "盟乙"),
        OverlayTeam(3, "codeyu", "行军", emptyList(), "10,20", null, 1, null, "盟甲"),
    )
    @Test fun playerHeroSkillAndExactUnionCanBeCombinedWithoutDroppingSourceTeams() {
        assertEquals(listOf(1, 2), filterOverlayTeams(teams, OverlayFilters(player = "青山")).map { it.teamId })
        assertEquals(listOf(1), filterOverlayTeams(teams, OverlayFilters(hero = "太史")).map { it.teamId })
        assertEquals(listOf(1), filterOverlayTeams(teams, OverlayFilters(hero = "先驱")).map { it.teamId })
        assertEquals(listOf(1), filterOverlayTeams(teams, OverlayFilters(player = "青山", hero = "先驱", union = "盟甲")).map { it.teamId })
        assertTrue(filterOverlayTeams(teams, OverlayFilters(player = "青山", hero = "刘备", union = "盟甲")).isEmpty())
        assertEquals(listOf(3), filterOverlayTeams(teams, OverlayFilters(player = " CODEYU ")).map { it.teamId })
        assertEquals(teams, filterOverlayTeams(teams, OverlayFilters()))
        assertEquals(3, teams.size)
    }
    @Test fun armyStateFilterIsExactAndCombinesWithOtherFilters() {
        assertEquals(listOf(1, 3), filterOverlayTeams(teams, OverlayFilters(armyState = "行军")).map { it.teamId })
        assertEquals(listOf(2), filterOverlayTeams(teams, OverlayFilters(player = "青山", hero = "刘备", union = "盟乙", armyState = "驻守")).map { it.teamId })
        assertTrue(filterOverlayTeams(teams, OverlayFilters(hero = "刘备", armyState = "行军")).isEmpty())
        val going = teams[1].copy(stateText = "驻守前往")
        assertTrue(filterOverlayTeams(listOf(going), OverlayFilters(armyState = "驻守")).isEmpty())
        assertEquals(teams, filterOverlayTeams(teams, OverlayFilters()))
    }
    @Test fun arrivalRangeCombinesWithPlayerStateAndUpdatesOverTime() {
        val moving = teams[0].copy(arrivalAt = 1060)
        val filter = OverlayFilters(player = "青山", hero = "太史", union = "盟甲", armyState = "行军", arrival = ArrivalWindow(30, 120))
        assertEquals(listOf(moving), filterOverlayTeams(listOf(moving, teams[1]), filter, 1000))
        assertTrue(filterOverlayTeams(listOf(moving), filter, 1031).isEmpty())
        assertTrue(filterOverlayTeams(listOf(moving.copy(arrivalAt = null)), filter, 1000).isEmpty())
    }
    @Test fun teamMappingKeepsCarriedSkillsAndStructuredUnion() {
        val hero = BattlefieldHero("大营", 1, 1, "刘备", 40, 1, listOf(BattlefieldSkill("战必断金", 10)))
        val presentation = BattlefieldTeamPresentation(1, listOf(hero), "", "10,20", "", "行军", "", "", null, null)
        val event = BattlefieldEvent("march:1", 1, EventCategory.MARCH, EventPriority.NORMAL, "玩家 · 标题盟", "",
            teamContext = BattlefieldTeamContext(7, unionName = "结构化同盟"), teamPresentation = presentation, target = EventTarget.Team(1))
        val store = OverlayTeamStore()
        val value = store.accept(BattlefieldSnapshot(CaptureStatus(true, "", 1), BattlefieldMetrics(1, 0, 0, 0), listOf(event)))
        assertEquals("结构化同盟", value.teams.single().unionName)
        assertEquals(listOf("战必断金 Lv.10"), value.teams.single().heroes.single().skills)
        assertEquals("大营", value.teams.single().heroes.single().position)
    }
}
