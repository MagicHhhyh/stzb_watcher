package com.local.stzb.domain.battlefield

/** 相对于当前时刻的剩余秒数，边界均包含；null 表示该侧不限。 */
data class ArrivalWindow(val minSeconds: Long? = null, val maxSeconds: Long? = null) {
    init {
        require(minSeconds == null || minSeconds >= 0)
        require(maxSeconds == null || maxSeconds >= 0)
        require(minSeconds == null || maxSeconds == null || minSeconds <= maxSeconds)
    }
    val active get() = minSeconds != null || maxSeconds != null
    fun matches(arrivalAt: Long?, nowSeconds: Long): Boolean {
        if (!active) return true
        if (arrivalAt == null || arrivalAt <= 0 || arrivalAt < nowSeconds) return false
        val remaining = arrivalAt - nowSeconds
        return (minSeconds == null || remaining >= minSeconds) && (maxSeconds == null || remaining <= maxSeconds)
    }
    val label get() = if (!active) "到达时间：不限" else "剩余 ${minSeconds ?: 0}～${maxSeconds?.toString() ?: "不限"} 秒"
}
