package com.local.stzb

import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock

/** 多次进入 Activity 只初始化一次；失败后允许重试，不将半初始化当作成功。 */
class PersonalStartupInitializer(private val initialize: () -> Unit) {
    private val mutex = Mutex()
    private var initialized = false

    suspend fun ensureInitialized() = mutex.withLock {
        if (!initialized) {
            initialize()
            initialized = true
        }
    }
}
