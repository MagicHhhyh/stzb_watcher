package com.local.stzb.feature.battlefield

import com.local.stzb.domain.battlefield.*
import org.junit.Assert.*
import org.junit.Test

class BattlefieldArmyStateFilterTest {
    @Test fun selectedStateOnlyIncludesExactMatchingTeamsAndClearingRestoresEvents() {
        val stationed = BattlefieldEvent("march:1", 1, EventCategory.MARCH, EventPriority.NORMAL, "甲", "",
            teamContext = BattlefieldTeamContext(1, stateText = "驻守"))
        val going = stationed.copy(id = "march:2", teamContext = BattlefieldTeamContext(2, stateText = "驻守前往"))
        val battle = stationed.copy(id = "battle:3", category = EventCategory.BATTLE, teamContext = null)
        val events = listOf(stationed, going, battle)
        assertEquals(listOf(stationed), filterBattlefieldArmyState(events, "驻守"))
        assertEquals(listOf(going), filterBattlefieldArmyState(events, "驻守前往"))
        assertTrue(filterBattlefieldArmyState(events, "返回中").isEmpty())
        assertEquals(events, filterBattlefieldArmyState(events, ""))
        val arriving = going.copy(teamContext = going.teamContext!!.copy(arrivalAt = 1060))
        assertEquals(listOf(arriving), filterBattlefieldArmyState(listOf(arriving, battle), "驻守前往", ArrivalWindow(30, 120), 1000))
        assertTrue(filterBattlefieldArmyState(listOf(arriving, battle), "驻守前往", ArrivalWindow(30, 120), 1031).isEmpty())
    }
}
