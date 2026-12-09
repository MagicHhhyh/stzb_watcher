package com.local.stzb.feature.companion

import android.app.Application
import android.database.sqlite.SQLiteOpenHelper
import com.example.myapplication.*
import com.local.stzb.data.battlefield.BattlefieldEventMapper
import com.local.stzb.domain.battlefield.*
import com.local.stzb.feature.overlay.*
import org.json.JSONArray
import org.json.JSONObject
import org.junit.Assert.*
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.RuntimeEnvironment
import org.robolectric.annotation.Config
import java.io.File

@RunWith(RobolectricTestRunner::class)
@Config(sdk = [33], application = Application::class)
class CompanionAndroidStorageTest {
    @Test fun realAndroidSqliteJournalDedupScopeAndOverlaySkillsWorkTogether() {
        val context = RuntimeEnvironment.getApplication()
        val database = "companion_storage_test.db"
        try {
            HeroNameResolver.init(context)
            SkillNameResolver.init(context)
            LocalStzbRepository.switchDatabase(context, database)
            val contract = JSONObject(File("../../protocol/contracts/battle-report-pc-parity.json").readText())
            val decoded = contract.getJSONArray("cases").getJSONObject(0).getJSONArray("payload").toString()
            val parsed = LocalFullBattleParser.parse(LocalStzbPacket("10", 2, "sync", "fixture", "", decoded, ""))
            LocalStzbRepository.companionApply(database, parsed)
            val batch = LocalStzbRepository.companionChanges(0, expectedDatabase = database)
            assertEquals(1, batch.getJSONArray("records").length())
            val record = batch.getJSONArray("records").getJSONObject(0).getJSONObject("payload")
            assertEquals(900001, record.getInt("battle_id"))
            assertEquals("1,200001,10;6,200002,5;", record.getString("all_skill_info"))
            LocalStzbRepository.companionApply(database, parsed)
            assertEquals(0, LocalStzbRepository.companionChanges(batch.getLong("nextCursor"), expectedDatabase = database).getJSONArray("records").length())
            assertTrue(runCatching { LocalStzbRepository.companionApply("other.db", parsed) }.isFailure)
            val insight = LocalStzbRepository.load13A2TeamInsight(123456, "测试甲", listOf(10004), "0,3,2,1,")
            assertTrue(checkNotNull(insight.lineup).heroes.first().skills.any { it.skillId == 200001L })
            val raw = checkNotNull(javaClass.classLoader?.getResource("battlefield/5028_move_sample.json")).readText()
            val scene = JSONArray(raw)
            val army = scene.getJSONObject(6).getJSONArray("42")
            scene.put(6, JSONObject().put("123456", army))
            val users = scene.getJSONObject(1).getJSONArray("7")
            users.put(0, "测试甲"); users.getJSONArray(12).put(2, "测试同盟")
            val move = checkNotNull(LocalBattleMonitorParser.parse(scene.toString())).moves.single()
            val event = BattlefieldEventMapper.fromMove(move, insight)
            val state = OverlayTeamStore().accept(BattlefieldSnapshot(CaptureStatus(true, "", 1), BattlefieldMetrics(1, 0, 0, 0), listOf(event)))
            assertTrue(state.teams.single().heroes.first().skills.any { it.contains("衣带密诏") })
            assertEquals(1, filterOverlayTeams(state.teams, OverlayFilters(player = "测试甲", hero = "张辽", union = "测试同盟")).size)
            // 行军到达时间在内存与落库恢复后保持一致，不再恢复为旧部队时间。
            army.put(28, 9001)
            scene.put(18, 10)
            scene.put(29, JSONObject().put("9001", JSONArray("[10001,10002,1700000000,10003,1700000010,5,30,1,1,1,1,80,0,0]")))
            LocalBattleMonitorStore.clear()
            LocalBattleMonitorStore.update(checkNotNull(LocalBattleMonitorParser.parse(scene.toString())), "5026")
            val merged = checkNotNull(LocalBattleMonitorStore.latest())
            assertEquals(1_700_000_040L, merged.moves.single().arriveTime)
            LocalStzbRepository.saveBattleMonitor(merged, "5026")
            val restored = LocalStzbRepository.loadMonitorMoves(0).single()
            assertEquals(1_700_000_040L, restored.arriveTime)
            assertTrue(restored.observedAt > 0)
            LocalStzbRepository.switchDatabase(context, "other.db")
            assertTrue(runCatching { LocalStzbRepository.companionChanges(0, expectedDatabase = database) }.isFailure)
        } finally {
            LocalBattleMonitorStore.clear()
            val helper = LocalStzbRepository::class.java.getDeclaredField("dbHelper").apply { isAccessible = true }
            (helper.get(LocalStzbRepository) as? SQLiteOpenHelper)?.close()
            helper.set(LocalStzbRepository, null)
            context.deleteDatabase(database)
            context.deleteDatabase("other.db")
        }
    }
}
