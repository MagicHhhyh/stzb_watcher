package com.local.stzb.feature.companion

import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.ensureActive
import okhttp3.HttpUrl
import okhttp3.HttpUrl.Companion.toHttpUrl
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody
import org.json.JSONArray
import org.json.JSONObject
import java.util.concurrent.TimeUnit

data class CompanionSession(
    val address: String, val token: String, val deviceId: String, val database: String,
    val localProfileId: String, val localDatabase: String,
    val pullCursor: Long = 0, val pushCursor: Long = 0, val lastSyncAt: Long = 0,
)
data class SyncRecord(val seq: Long, val payload: JSONObject)
data class SyncBatch(val records: List<SyncRecord>, val nextCursor: Long, val hasMore: Boolean)
data class SyncProgress(val downloaded: Int = 0, val uploaded: Int = 0)

interface CompanionLocalStore {
    fun changes(after: Long): SyncBatch
    fun apply(payloads: List<JSONObject>)
}

fun companionAddress(value: String): HttpUrl {
    val input = value.trim()
    val explicitScheme = input.contains("://")
    val parsed = runCatching { (if (explicitScheme) input else "http://$input").toHttpUrl() }
        .getOrElse { throw IllegalArgumentException("请输入电脑 IP，例如 192.168.1.10；端口默认 8080") }
    val url = if (!explicitScheme && !Regex(":\\d+/?$").containsMatchIn(input)) {
        parsed.newBuilder().port(8080).build()
    } else parsed
    require(url.scheme in setOf("http", "https") && url.username.isBlank() && url.password.isBlank()
        && url.query == null && url.fragment == null && url.encodedPath == "/") { "请输入电脑 IP，例如 192.168.1.10；也支持 IP:端口或完整网址" }
    return url
}

class CompanionSync(private val client: OkHttpClient = OkHttpClient.Builder()
    .connectTimeout(10, TimeUnit.SECONDS).callTimeout(30, TimeUnit.SECONDS)
    .followRedirects(false).followSslRedirects(false).build()) {
    suspend fun pair(address: String, code: String, deviceName: String, profileId: String, database: String): CompanionSession = withContext(Dispatchers.IO) {
        require(code.matches(Regex("[0-9]{6}"))) { "配对码应为6位数字" }
        val base = companionAddress(address)
        val result = request(base, "/api/companion/pair", "", JSONObject().put("code", code).put("deviceName", deviceName))
        check(result.optInt("protocolVersion") == 1) { "互联协议不兼容，请更新电脑端" }
        CompanionSession(base.toString(), result.getString("token"), result.getString("deviceId"), result.getString("database"), profileId, database)
    }

    suspend fun synchronize(
        original: CompanionSession, local: CompanionLocalStore,
        checkpoint: (CompanionSession) -> Unit, progress: (SyncProgress) -> Unit = {},
    ): CompanionSession = withContext(Dispatchers.IO) {
        val base = companionAddress(original.address)
        var session = original
        var totals = SyncProgress()
        val status = request(base, "/api/companion/status", session.token)
        check(status.getString("database") == session.database && status.optInt("protocolVersion") == 1) { "电脑数据库或协议发生变化，请重新配对" }
        var more: Boolean
        do {
            currentCoroutineContext().ensureActive()
            val result = request(base, "/api/companion/battles?after=${session.pullCursor}&limit=100", session.token)
            val batch = readBatch(result)
            currentCoroutineContext().ensureActive()
            validateCursor(session.pullCursor, batch)
            local.apply(batch.records.map { it.payload })
            session = session.copy(pullCursor = batch.nextCursor)
            checkpoint(session)
            totals = totals.copy(downloaded = totals.downloaded + batch.records.size)
            progress(totals)
            more = batch.hasMore
        } while (more)
        do {
            currentCoroutineContext().ensureActive()
            val batch = local.changes(session.pushCursor)
            validateCursor(session.pushCursor, batch)
            if (batch.records.isNotEmpty()) {
                val records = JSONArray()
                batch.records.forEach { records.put(JSONObject().put("seq", it.seq).put("payload", it.payload)) }
                val result = request(base, "/api/companion/battles", session.token, JSONObject().put("records", records))
                check(result.optInt("accepted", -1) == batch.records.size) { "电脑未确认全部战报，本批保留等待重试" }
            }
            currentCoroutineContext().ensureActive()
            session = session.copy(pushCursor = batch.nextCursor)
            checkpoint(session)
            totals = totals.copy(uploaded = totals.uploaded + batch.records.size)
            progress(totals)
            more = batch.hasMore
        } while (more)
        session.copy(lastSyncAt = System.currentTimeMillis()).also(checkpoint)
    }

    private fun validateCursor(previous: Long, batch: SyncBatch) {
        check(batch.nextCursor >= previous && (!batch.hasMore || batch.nextCursor > previous)) { "同步游标无进展，已停止以避免重复循环" }
        check(batch.records.size <= 100 && batch.records.all { it.seq > previous && it.seq <= batch.nextCursor && it.payload.optInt("battle_id") > 0 }) { "同步战报或游标格式不正确" }
    }

    private fun request(base: HttpUrl, path: String, token: String, body: JSONObject? = null): JSONObject {
        val builder = Request.Builder().url(checkNotNull(base.resolve(path)))
        if (token.isNotBlank()) builder.header("X-STZB-Sync", token)
        if (body != null) builder.post(body.toString().toRequestBody("application/json; charset=utf-8".toMediaType()))
        client.newCall(builder.build()).execute().use { response ->
            val bytes = response.body?.byteStream()?.use { it.readNBytes(8 * 1024 * 1024 + 1) } ?: error("电脑未返回数据")
            check(bytes.size <= 8 * 1024 * 1024) { "电脑返回的同步批次过大" }
            val result = runCatching { JSONObject(bytes.toString(Charsets.UTF_8)) }.getOrElse { error("电脑接口返回无效内容，请更新并重启PC服务") }
            check(response.isSuccessful && result.optBoolean("ok")) { result.optString("error", "电脑连接失败：HTTP ${response.code}") }
            return result
        }
    }

    companion object {
        fun readBatch(value: JSONObject): SyncBatch {
            val records = value.getJSONArray("records")
            return SyncBatch((0 until records.length()).map { index ->
                val row = records.getJSONObject(index)
                SyncRecord(row.getLong("seq"), row.getJSONObject("payload"))
            }, value.getLong("nextCursor"), value.getBoolean("hasMore"))
        }
    }
}
