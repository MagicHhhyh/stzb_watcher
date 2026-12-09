package com.local.stzb.feature.capture

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.CoroutineDispatcher
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.collectLatest
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

class CaptureConsoleViewModel(
    private val controller: CaptureConsoleController,
    private val worker: CoroutineDispatcher = Dispatchers.IO,
) : ViewModel() {
    private val mutableState = MutableStateFlow(CaptureConsoleUiState())
    val state: StateFlow<CaptureConsoleUiState> = mutableState.asStateFlow()
    private var logs = emptyList<String>()
    private var autoStartConsidered = false
    private var startPending = false

    init {
        viewModelScope.launch {
            controller.observe().collectLatest { runtime ->
                logs = runtime.logs
                val current = mutableState.value
                mutableState.value = current.copy(
                    running = runtime.running,
                    nativeReady = runtime.nativeReady,
                    socksHost = runtime.socksHost,
                    socksPort = runtime.socksPort,
                    packetCount = runtime.packetCount,
                    selectedApp = current.selectedApp ?: runtime.targetPackage.takeIf(String::isNotBlank)?.let { InstalledApp(it, it) },
                    visibleLogs = filterParsedLogs(runtime.logs, current.protocolFilter),
                    evidence = runtime.evidence,
                    autoStartEnabled = runtime.autoStartEnabled,
                )
                if (!autoStartConsidered) {
                    autoStartConsidered = true
                    if (runtime.autoStartEnabled && !runtime.running && runtime.targetPackage.isNotBlank() && runtime.nativeReady) {
                        startPending = true
                        mutableState.value = mutableState.value.copy(requestVpnPermission = true, message = "正在恢复上次游戏的抓包")
                    }
                }
            }
        }
    }

    fun onIntent(intent: CaptureConsoleIntent) {
        when (intent) {
            is CaptureConsoleIntent.SetAutoStart -> perform {
                controller.setAutoStartEnabled(intent.enabled)
                if (!intent.enabled) startPending = false
                mutableState.value = mutableState.value.copy(autoStartEnabled = intent.enabled,
                    requestVpnPermission = intent.enabled && mutableState.value.requestVpnPermission)
                if (intent.enabled && !mutableState.value.running && mutableState.value.selectedApp != null && mutableState.value.nativeReady) {
                    startPending = true
                    mutableState.value = mutableState.value.copy(requestVpnPermission = true)
                }
            }
            is CaptureConsoleIntent.SetProtocolFilter -> mutableState.value = mutableState.value.copy(
                protocolFilter = intent.value,
                visibleLogs = filterParsedLogs(logs, intent.value),
            )
            is CaptureConsoleIntent.SelectApp -> mutableState.value = mutableState.value.copy(selectedApp = intent.app, message = null)
            CaptureConsoleIntent.LoadApps -> perform { mutableState.value = mutableState.value.copy(apps = controller.installedApps()) }
            CaptureConsoleIntent.RequestStart -> {
                if (mutableState.value.selectedApp == null) mutableState.value = mutableState.value.copy(message = "请先选择目标 App")
                else if (!mutableState.value.nativeReady) mutableState.value = mutableState.value.copy(message = "抓包 native 组件不可用")
                else {
                    startPending = true
                    mutableState.value = mutableState.value.copy(requestVpnPermission = true, message = null)
                }
            }
            CaptureConsoleIntent.StartApproved -> {
                if (!startPending || mutableState.value.busy || mutableState.value.running) return
                val target = mutableState.value.selectedApp?.packageName ?: return
                startPending = false
                mutableState.value = mutableState.value.copy(requestVpnPermission = false)
                perform("抓包启动请求已发送") {
                    controller.start(target)
                    mutableState.value = mutableState.value.copy(autoStartEnabled = true)
                }
            }
            CaptureConsoleIntent.VpnPermissionHandled -> mutableState.value = mutableState.value.copy(requestVpnPermission = false)
            CaptureConsoleIntent.Stop -> {
                startPending = false
                perform("已停止抓包并关闭自动恢复") {
                    controller.stop()
                    mutableState.value = mutableState.value.copy(autoStartEnabled = false, requestVpnPermission = false)
                }
            }
            CaptureConsoleIntent.Clear -> perform("已清空内存日志与监控状态") { controller.clear() }
            is CaptureConsoleIntent.Message -> {
                startPending = false
                mutableState.value = mutableState.value.copy(message = intent.value, requestVpnPermission = false)
            }
        }
    }

    suspend fun prepareExport(kind: CaptureExportKind): CaptureExport? = withContext(worker) { controller.prepareExport(kind) }

    private fun perform(success: String? = null, block: suspend () -> Unit) {
        mutableState.value = mutableState.value.copy(busy = true, message = null)
        viewModelScope.launch {
            runCatching { withContext(worker) { block() } }
                .onSuccess { mutableState.value = mutableState.value.copy(busy = false, message = success) }
                .onFailure { mutableState.value = mutableState.value.copy(busy = false, message = it.message ?: "操作失败") }
        }
    }
}
