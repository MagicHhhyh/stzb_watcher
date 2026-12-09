package com.local.stzb.data.battlefield

import com.example.myapplication.*
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.runBlocking
import org.json.JSONArray
import org.json.JSONObject
import org.junit.After
import org.junit.Assert.*
import org.junit.Test

class BattlefieldExtendedPayloadTest {
    @After fun cleanup() = LocalBattleMonitorStore.clear()

    private fun payload(extended: Boolean = true): JSONArray {
        val raw = checkNotNull(javaClass.classLoader?.getResource("battlefield/5028_move_sample.json")).readText()
        return JSONArray(raw).apply {
            if (extended) { put(JSONObject()); put(JSONArray()); put(JSONObject()) }
        }
    }

    private fun parse(value: JSONArray) = LocalBattleMonitorParser.parse(value.toString(), sourceLabel = "fixture")

    @Test fun extendedPayloadPreservesKnownCoreFieldsAndAllSlots() {
        val old = checkNotNull(parse(payload(false)))
        val new = checkNotNull(parse(payload()))
        assertEquals(34, new.rawLength)
        assertEquals(old.moves, new.moves)
        assertEquals(old.subjects, new.subjects)
        assertEquals(old.marker, new.marker)
        assertEquals(old.mapStates, new.mapStates)
        assertEquals(old.realMarches, new.realMarches)
        assertEquals(old.blockMode, new.blockMode)
        assertEquals(old.blockId, new.blockId)
        assertEquals(34, new.slotPayloads.size)
    }

    @Test fun extendedFramesPublishArmyAfterCompleteBaselineThenHandleDeletion() {
        val first = payload().put(18, 0)
        assertFalse(LocalBattleMonitorStore.update(checkNotNull(parse(first)), "5026"))
        assertFalse(LocalBattleMonitorStore.hasBaseline())
        assertNull(LocalBattleMonitorStore.latest())
        val last = payload().put(6, JSONObject()).put(18, 10)
        assertTrue(LocalBattleMonitorStore.update(checkNotNull(parse(last)), "5026"))
        assertTrue(LocalBattleMonitorStore.hasBaseline())
        assertEquals(listOf(42), LocalBattleMonitorStore.latest()!!.moves.map { it.teamId })
        val remove = payload().put(6, JSONObject().put("42", JSONArray("[0]"))).put(18, 11)
        assertTrue(LocalBattleMonitorStore.update(checkNotNull(parse(remove)), "5028"))
        assertTrue(LocalBattleMonitorStore.latest()!!.moves.isEmpty())
    }

    @Test fun malformedCoreAndUnsupportedLengthsAreRejected() {
        for (index in listOf(1, 3, 6, 14, 15, 21, 22, 23, 29)) {
            assertNull("slot $index", parse(payload().put(index, JSONArray())))
        }
        for (index in listOf(7, 9, 11)) assertNull(parse(payload().put(index, JSONObject())))
        assertNull(parse(payload().put(18, "invalid")))
        assertNull(parse(payload().put(JSONObject())))
    }

    @Test fun mapTileIdsCannotBecomeFakeArmyIds() {
        val mapOnly = payload().put(6, JSONObject()).put(14, JSONObject().put("10004", JSONObject()))
        val parsed = checkNotNull(parse(mapOnly))
        assertEquals(listOf(10004), parsed.mapStates.map { it.wid })
        assertTrue(parsed.teamIds.isEmpty())
        assertTrue(parsed.moves.isEmpty())
    }

    @Test fun extendedArmyActuallyReachesBattlefieldEvents() = runBlocking {
        val parsed = checkNotNull(parse(payload()))
        LocalBattleMonitorStore.update(parsed, "5026")
        val source = object : LegacyBattlefieldSource {
            override fun captureRunning() = true
            override fun lastEventAt() = 1700000000L
            override fun moves() = LocalBattleMonitorStore.latest()!!.moves
            override fun battles() = emptyList<LocalFullBattle>()
            override fun sieges() = emptyList<LocalBattleField>()
        }
        val repository = LegacyBattlefieldRepository(source, Dispatchers.Unconfined) { 1700000000L }
        repository.refresh()
        val snapshot = repository.observeSnapshot().first()
        assertEquals(1, snapshot.events.size)
        assertEquals("测试玩家 · 测试同盟", snapshot.events.single().title)
        assertEquals(1, snapshot.metrics.activeMarches)
        assertTrue(snapshot.capture.running)
    }
}
