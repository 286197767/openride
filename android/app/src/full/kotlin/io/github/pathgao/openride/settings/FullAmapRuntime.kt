package io.github.pathgao.openride.settings

import android.content.Context
import com.amap.api.maps.MapsInitializer
import com.amap.api.navi.AMapNavi
import com.amap.api.navi.NaviSetting

/**
 * `full` 变体的高德初始化（ANDROID 6.6）。顺序照官方文档：先隐私合规，再 setApiKey；两者都必须在
 * `AMapNavi.getInstance()` / 构造 MapView 之前完成。
 *
 * 两个 SDK 分开 try：导航 SDK 缺库时地图仍可能可用，不要因为一个失败就两个都不设。
 */
class FullAmapRuntime : AmapRuntime {
    override fun install(context: Context, sdkKey: String, consented: Boolean): Boolean {
        if (!consented) return false
        var any = false

        any = runCatching {
            NaviSetting.updatePrivacyShow(context, true, true)
            NaviSetting.updatePrivacyAgree(context, true)
            true
        }.getOrDefault(false) || any

        any = runCatching {
            MapsInitializer.updatePrivacyShow(context, true, true)
            MapsInitializer.updatePrivacyAgree(context, true)
            true
        }.getOrDefault(false) || any

        any = runCatching {
            AMapNavi.setApiKey(context, sdkKey)
            true
        }.getOrDefault(false) || any

        any = runCatching {
            MapsInitializer.setApiKey(sdkKey)
            true
        }.getOrDefault(false) || any

        return any
    }
}
