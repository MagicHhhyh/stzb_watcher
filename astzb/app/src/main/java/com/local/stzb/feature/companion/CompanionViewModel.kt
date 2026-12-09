package com.local.stzb.feature.companion

import android.os.Build
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.example.myapplication.LocalFullBattleParser
import com.example.myapplication.LocalStzbPacket
import com.example.myapplication.LocalStzbRepository
import com.local.stzb.StzbApplication
import kotlinx.coroutines.*
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import org.json.JSONArray
import org.json.JSONObject

data class CompanionUiState(
    val address: String = "", val code: String = "", val session: CompanionSession? = null,
    val busy: Boolean = false, val autoSync: Boolean = true, val message: String = "电脑和手机连接同一局域网后配对",
    val downloaded: Int = 0, val uploaded: Int = 0,
)

class CompanionViewModel(private val app: StzbApplication) : ViewModel() {
    private val sessionLock = Any()
    private var generation = 0
    private val preferences = app.getSharedPreferences("companion_link", 0)
    private val sync = CompanionSync()
    private val mutable = MutableStateFlow(CompanionUiState(address = preferences.getString("address", "").orEmpty(),
        session = loadSession(), autoSync = preferences.getBoolean("auto", true)))
    val state = mutable.asStateFlow()
    private var timer: Job? = null
    private var operation: Job? = null

    fun address(value: String) { mutable.value = mutable.value.copy(address = value) }
    fun code(value: String) { mutable.value = mutable.value.copy(code = value.filter(Char::isDigit).take(6)) }
    fun auto(value: Boolean) {
        preferences.edit().putBoolean("auto", value).apply()
        mutable.value = mutable.value.copy(autoSync = value)
    }
    fun active(value: Boolean) {
        if (!value) { timer?.cancel(); timer = null; operation?.cancel(); return }
        if (timer?.isActive == true) return
        timer = viewModelScope.launch {
            while (isActive) {
                if (mutable.value.autoSync && mutable.value.session != null) synchronize()
                delay(30_000)
            }
        }
    }
    fun pair() = launchOperation {
        val profile = checkNotNull(app.profileSnapshot().current) { "请先选择本地档案" }
        val value = sync.pair(mutable.value.address, mutable.value.code, Build.MODEL, profile.profileId, profile.databaseName)
        saveSession(value)
        mutable.value = mutable.value.copy(code = "", session = value, message = "配对成功，请确认两端属于同一区服后立即同步")
    }
    fun disconnect() {
        synchronized(sessionLock) {
            generation++
            operation?.cancel()
            preferences.edit().remove("session").commit()
        }
        mutable.value = mutable.value.copy(session = null, busy = false, message = "已断开互联，本地数据保留")
    }
    fun synchronize() {
        val session = mutable.value.session ?: return
        launchOperation {
            val profile = checkNotNull(app.profileSnapshot().current)
            check(profile.profileId == session.localProfileId && profile.databaseName == session.localDatabase) { "本地档案已切换，请断开后重新配对，避免混入其他区服" }
            val owner = synchronized(sessionLock) { generation }
            val local = object : CompanionLocalStore {
                override fun changes(after: Long) = CompanionSync.readBatch(LocalStzbRepository.companionChanges(after, expectedDatabase = session.localDatabase))
                override fun apply(payloads: List<JSONObject>) {
                    if (payloads.isEmpty()) return
                    val rows = JSONArray()
                    payloads.forEach { rows.put(it) }
                    val decoded = JSONArray().put(0).put(rows).toString()
                    val battles = LocalFullBattleParser.parse(LocalStzbPacket("10", 2, "pc-sync", "pc-sync", "", decoded, ""))
                    check(battles.size == payloads.size) { "收到的战报无法完整解析，本批不前移游标" }
                    LocalStzbRepository.companionApply(session.localDatabase, battles)
                }
            }
            mutable.value = mutable.value.copy(downloaded = 0, uploaded = 0, message = "正在同步，首次数据较多请稍候…")
            val result = sync.synchronize(session, local, { value ->
                synchronized(sessionLock) {
                    if (generation != owner) throw CancellationException("连接已断开")
                    saveSession(value)
                }
            }) { progress ->
                mutable.value = mutable.value.copy(downloaded = progress.downloaded, uploaded = progress.uploaded)
            }
            mutable.value = mutable.value.copy(session = result, message = "同步完成，重复战报已合并")
        }
    }
    private fun launchOperation(block: suspend () -> Unit) {
        if (mutable.value.busy) return
        mutable.value = mutable.value.copy(busy = true)
        operation = viewModelScope.launch {
            try { block() }
            catch (cancel: CancellationException) { throw cancel }
            catch (error: Exception) { mutable.value = mutable.value.copy(message = error.message ?: "互联失败，进度已保留") }
            finally { mutable.value = mutable.value.copy(busy = false, session = loadSession()) }
        }
    }
    private fun saveSession(value: CompanionSession) {
        val json = JSONObject().put("address", value.address).put("token", value.token).put("deviceId", value.deviceId)
            .put("database", value.database).put("profile", value.localProfileId).put("localDatabase", value.localDatabase)
            .put("pull", value.pullCursor).put("push", value.pushCursor).put("last", value.lastSyncAt)
        check(preferences.edit().putString("session", json.toString()).putString("address", value.address).commit()) { "无法保存同步进度，请检查手机剩余空间后重试" }
    }
    private fun loadSession(): CompanionSession? = runCatching {
        val json = JSONObject(preferences.getString("session", null) ?: return null)
        CompanionSession(json.getString("address"), json.getString("token"), json.getString("deviceId"), json.getString("database"),
            json.getString("profile"), json.getString("localDatabase"), json.optLong("pull"), json.optLong("push"), json.optLong("last"))
    }.getOrNull()
}
