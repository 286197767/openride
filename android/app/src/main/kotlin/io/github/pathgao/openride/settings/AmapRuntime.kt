package io.github.pathgao.openride.settings

import android.content.Context

/**
 * 运行时把 Key 和隐私同意状态交给高德 SDK。实现只在 `full` 变体里（FullAmapRuntime）：高德是闭源依赖，
 * 主源集不编译期引用它，`foss` 变体里找不到实现就返回 false（K2）。
 */
interface AmapRuntime {
    /** @return 是否至少有一个高德 SDK 接受了调用 */
    fun install(context: Context, sdkKey: String, consented: Boolean): Boolean
}

object AmapRuntimes {
    private var impl: AmapRuntime? = null
    private var lookupFailed = false

    fun install(context: Context, sdkKey: String, consented: Boolean): Boolean {
        if (!consented || sdkKey.isBlank()) return false
        val runtime = impl ?: load()?.also { impl = it } ?: return false
        return runCatching { runtime.install(context.applicationContext, sdkKey, true) }.getOrDefault(false)
    }

    private fun load(): AmapRuntime? {
        if (lookupFailed) return null
        return runCatching {
            Class.forName("io.github.pathgao.openride.settings.FullAmapRuntime")
                .getDeclaredConstructor().newInstance() as AmapRuntime
        }.getOrNull().also { if (it == null) lookupFailed = true }
    }
}
