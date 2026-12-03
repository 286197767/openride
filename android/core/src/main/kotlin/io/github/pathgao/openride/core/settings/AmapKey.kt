package io.github.pathgao.openride.core.settings

/**
 * 高德 Key 的本地格式规则（ANDROID 6.6）：Android SDK Key 和 Web 服务 Key 都是 32 位十六进制。
 *
 * 这里只检查形状；Key 是否有效、是否绑定了当前包名和签名，只有高德服务端知道。所以错误提示只说「格式不对」，
 * 不把格式通过当成可用（App 的 AmapKeys.usable 还要隐私同意）。
 */
object AmapKey {
    const val LENGTH = 32
    private val HEX = Regex("[0-9a-fA-F]{$LENGTH}")

    fun normalize(raw: String): String = raw.trim()

    fun isWellFormed(raw: String): Boolean = HEX.matches(normalize(raw))

    /** 设置页只显示首尾各 4 位，用来确认填的是哪一把，不把整把 Key 露在屏幕上 */
    fun masked(raw: String): String {
        val key = normalize(raw)
        if (key.isEmpty()) return ""
        if (key.length <= 8) return "•".repeat(key.length)
        return key.take(4) + "•".repeat(8) + key.takeLast(4)
    }
}
