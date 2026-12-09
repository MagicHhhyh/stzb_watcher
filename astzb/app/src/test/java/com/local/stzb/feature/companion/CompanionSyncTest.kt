package com.local.stzb.feature.companion

import kotlinx.coroutines.runBlocking
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import org.json.JSONArray
import org.json.JSONObject
import org.junit.After
import org.junit.Assert.*
import org.junit.Test

class CompanionSyncTest {
    private val server = MockWebServer().apply { start() }
    @After fun stop() = server.shutdown()
    private val client = CompanionSync()
    private fun session() = CompanionSession(server.url("/").toString(), "secret-token", "device", "pc.db", "profile", "phone.db")
    private fun payload(id: Int) = JSONObject().put("battle_id", id).put("attack_name", "测试玩家")
    private fun respond(value: JSONObject) = server.enqueue(MockResponse().setBody(value.put("ok", true).toString()).addHeader("Content-Type", "application/json"))
    private fun status() = respond(JSONObject().put("database", "pc.db").put("protocolVersion", 1))
    private fun page(cursor: Long, more: Boolean, vararg ids: Int) {
        val rows = JSONArray()
        ids.forEach { rows.put(JSONObject().put("seq", cursor).put("payload", payload(it))) }
        respond(JSONObject().put("records", rows).put("nextCursor", cursor).put("hasMore", more))
    }
    private class Local : CompanionLocalStore {
        val rows = linkedMapOf<Int, JSONObject>()
        var seq = 0L
        val changes = linkedMapOf<Long, JSONObject>()
        override fun apply(payloads: List<JSONObject>) {
            payloads.forEach { row ->
                val id = row.getInt("battle_id")
                if (rows[id]?.toString() != row.toString()) { rows[id] = row; changes[++seq] = row }
            }
        }
        override fun changes(after: Long): SyncBatch {
            val page = changes.filterKeys { it > after }.entries.take(100)
            return SyncBatch(page.map { SyncRecord(it.key, it.value) }, page.lastOrNull()?.key ?: after, false)
        }
    }

    @Test fun pullsPagesPushesLocalReportsAndPersistsBothCursors() = runBlocking {
        val local = Local().apply { apply(listOf(payload(99))) }
        status(); page(10, true, 11); page(20, false, 12)
        respond(JSONObject().put("accepted", 3))
        val checkpoints = mutableListOf<CompanionSession>()
        val result = client.synchronize(session(), local, checkpoints::add)
        assertEquals(setOf(99, 11, 12), local.rows.keys)
        assertEquals(20L, result.pullCursor)
        assertEquals(3L, result.pushCursor)
        assertTrue(result.lastSyncAt > 0)
        val requests = (0 until 4).map { server.takeRequest() }
        assertTrue(requests.all { it.getHeader("X-STZB-Sync") == "secret-token" })
        assertTrue(requests[2].path!!.contains("after=10"))
        assertEquals(3, JSONObject(requests[3].body.readUtf8()).getJSONArray("records").length())
    }

    @Test fun interruptedPullResumesFromLastCommittedPage() = runBlocking {
        val local = Local()
        status(); page(10, true, 11)
        server.enqueue(MockResponse().setResponseCode(503).setBody("{\"ok\":false,\"error\":\"offline\"}"))
        var saved = session()
        assertTrue(runCatching { client.synchronize(saved, local, { saved = it }) }.isFailure)
        assertEquals(10L, saved.pullCursor)
        assertEquals(setOf(11), local.rows.keys)
        status(); page(20, false, 12); respond(JSONObject().put("accepted", 2))
        val result = client.synchronize(saved, local, { saved = it })
        assertEquals(setOf(11, 12), local.rows.keys)
        assertEquals(20L, result.pullCursor)
        assertEquals(2L, result.pushCursor)
    }

    @Test fun partialAcknowledgementNeverAdvancesUploadCursor() = runBlocking {
        val local = Local().apply { apply(listOf(payload(99))) }
        status(); page(0, false); respond(JSONObject().put("accepted", 0))
        var saved = session()
        assertTrue(runCatching { client.synchronize(saved, local, { saved = it }) }.isFailure)
        assertEquals(0L, saved.pushCursor)
    }

    @Test fun stalledCursorAndChangedDatabaseAreRejected() = runBlocking {
        status(); page(0, true)
        assertTrue(runCatching { client.synchronize(session(), Local(), {}) }.isFailure)
        respond(JSONObject().put("database", "other.db").put("protocolVersion", 1))
        assertTrue(runCatching { client.synchronize(session(), Local(), {}) }.isFailure)
    }

    @Test fun pairingValidatesCodeAndKeepsLocalDatabaseBinding() = runBlocking {
        respond(JSONObject().put("token", "new-token").put("deviceId", "new-device").put("database", "pc.db").put("protocolVersion", 1))
        val result = client.pair("127.0.0.1:${server.port}", "001234", "phone", "role-a", "local-a.db")
        assertEquals("role-a", result.localProfileId)
        assertEquals("local-a.db", result.localDatabase)
        assertEquals("001234", JSONObject(server.takeRequest().body.readUtf8()).getString("code"))
        assertTrue(runCatching { client.pair(server.url("/").toString(), "123", "phone", "a", "a.db") }.isFailure)
        assertTrue(runCatching { companionAddress("http://user:password@localhost:8080/") }.isFailure)
        assertTrue(runCatching { companionAddress("http://localhost:8080/other?token=x") }.isFailure)
    }

    @Test fun shortComputerAddressDefaultsToPcPortAndPreservesExplicitUrls() {
        assertEquals("http://192.168.1.10:8080/", companionAddress(" 192.168.1.10 ").toString())
        assertEquals("http://192.168.1.10:9000/", companionAddress("192.168.1.10:9000").toString())
        assertEquals("http://192.168.1.10/", companionAddress("192.168.1.10:80").toString())
        assertEquals("https://example.com/", companionAddress("https://example.com").toString())
        assertEquals("http://localhost/", companionAddress("http://localhost").toString())
        assertTrue(runCatching { companionAddress("") }.isFailure)
        assertTrue(runCatching { companionAddress("192.168.1.10/path") }.isFailure)
    }
}
