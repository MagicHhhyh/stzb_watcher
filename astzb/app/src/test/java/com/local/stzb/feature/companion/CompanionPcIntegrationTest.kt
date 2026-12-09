package com.local.stzb.feature.companion

import kotlinx.coroutines.runBlocking
import org.json.JSONObject
import org.junit.Assert.*
import org.junit.Assume.assumeTrue
import org.junit.Test
import java.io.File

/** 测试时连接临时 Python/Flask 服务和真实 SQLite，不连接用户的业务数据库。 */
class CompanionPcIntegrationTest {
    @Test fun actualPcAndKotlinClientExchangeAndCompleteReports() = runBlocking {
        val setupPath = System.getenv("STZB_COMPANION_E2E")
        assumeTrue("需要临时互联服务", !setupPath.isNullOrBlank())
        val setup = JSONObject(File(checkNotNull(setupPath)).readText())
        val sync = CompanionSync()
        val session = sync.pair(setup.getString("address"), setup.getString("code"), "Kotlin integration", "test-profile", "phone.db")
        val data = linkedMapOf<Int, JSONObject>()
        val changes = linkedMapOf<Long, JSONObject>()
        var seq = 0L
        val local = object : CompanionLocalStore {
            override fun apply(payloads: List<JSONObject>) {
                payloads.forEach { payload ->
                    val id = payload.getInt("battle_id")
                    if (data[id]?.toString() != payload.toString()) { data[id] = payload; changes[++seq] = payload }
                }
            }
            override fun changes(after: Long): SyncBatch {
                val rows = changes.filterKeys { it > after }.entries.take(100)
                return SyncBatch(rows.map { SyncRecord(it.key, it.value) }, rows.lastOrNull()?.key ?: after, false)
            }
        }
        val phone = JSONObject(setup.getJSONObject("phoneReport").toString())
        local.apply(listOf(phone))
        var checkpoint = session
        sync.synchronize(checkpoint, local, { checkpoint = it })
        assertTrue(data.containsKey(990001))
        assertTrue(data.containsKey(990002))
        assertEquals("1,200001,10;6,200002,5;", data[990001]!!.getString("all_skill_info"))
        val detailed = JSONObject(data[990001].toString()).put("attack_all_hero_info", "100016,40,1000,900,100;100017,40,1000,900,100;100018,40,1000,900,100;")
        local.apply(listOf(detailed))
        sync.synchronize(checkpoint, local, { checkpoint = it })
        sync.synchronize(checkpoint, local, { checkpoint = it })
        assertEquals(3, data[990001]!!.getString("attack_all_hero_info").split(';').count { it.isNotBlank() })
        assertTrue(checkpoint.pushCursor > 0 && checkpoint.pullCursor > 0)
        val result = JSONObject().put("pcReportReceived", true).put("phoneReportSent", true)
            .put("detailCompleted", true).put("pullCursor", checkpoint.pullCursor).put("pushCursor", checkpoint.pushCursor)
        File(setup.getString("resultFile")).writeText(result.toString())
    }
}
