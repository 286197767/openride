package io.github.pathgao.openride.settings

import android.content.Context
import io.github.pathgao.openride.BuildConfig
import io.github.pathgao.openride.core.settings.AmapKey
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow

/** 当前生效的高德 Key：用户填的优先，没有时回退到构建期注入的（开发者和 CI 用 local.properties） */
data class AmapKeys(
    val sdk: String = "",
    val web: String = "",
    val sdkFromBuild: Boolean = false,
    val webFromBuild: Boolean = false,
    val consented: Boolean = false,
) {
    val configured: Boolean get() = sdk.isNotBlank()
    val usable: Boolean get() = consented && AmapKey.isWellFormed(sdk)
    val sdkMasked: String get() = AmapKey.masked(sdk)
    val webMasked: String get() = AmapKey.masked(web)
}

/**
 * App 内的「高德 Key」页（ANDROID 6.6 U13）。Key 只存本机、加密保存、不写日志；保存后调用方还要
 * [AmapRuntimes.install] 让 SDK 读到。按高德文档，Key 要在一切导航/地图接口之前设置；如果进程里已经用过
 * SDK，改 Key 后要重启 App 才生效，界面照实说明。
 */
object AmapKeyStore {
    private const val SDK = "amap.sdk"
    private const val WEB = "amap.web"
    private const val PREFS = "openride_settings"
    private const val CONSENT = "amap.consent"

    private var secrets: SecretStore? = null
    private var prefs: android.content.SharedPreferences? = null
    private val _keys = MutableStateFlow(AmapKeys())
    val keys: StateFlow<AmapKeys> = _keys

    fun init(context: Context) {
        if (secrets != null) return
        val app = context.applicationContext
        secrets = SecretStore(app)
        prefs = app.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
        reload()
    }

    /** 保存前由界面校验格式；[consented] 为用户勾选「已阅读并同意高德隐私政策」 */
    fun save(sdk: String, web: String, consented: Boolean) {
        val store = secrets ?: error("AmapKeyStore.init not called")
        store.put(SDK, AmapKey.normalize(sdk))
        val webKey = AmapKey.normalize(web)
        if (webKey.isEmpty()) store.remove(WEB) else store.put(WEB, webKey)
        prefs?.edit()?.putBoolean(CONSENT, consented)?.apply()
        reload()
    }

    fun clear() {
        secrets?.remove(SDK)
        secrets?.remove(WEB)
        prefs?.edit()?.putBoolean(CONSENT, false)?.apply()
        reload()
    }

    private fun reload() {
        val userSdk = secrets?.get(SDK)
        val userWeb = secrets?.get(WEB)
        val buildSdk = BuildConfig.AMAP_KEY
        val buildWeb = BuildConfig.AMAP_WEB_KEY
        _keys.value = AmapKeys(
            sdk = userSdk ?: buildSdk,
            web = userWeb ?: buildWeb,
            sdkFromBuild = userSdk == null && buildSdk.isNotBlank(),
            webFromBuild = userWeb == null && buildWeb.isNotBlank(),
            consented = prefs?.getBoolean(CONSENT, false) ?: false,
        )
    }
}
