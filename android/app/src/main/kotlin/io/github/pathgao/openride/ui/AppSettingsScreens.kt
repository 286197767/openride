package io.github.pathgao.openride.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import io.github.pathgao.openride.BuildConfig
import io.github.pathgao.openride.core.link.Session
import io.github.pathgao.openride.hub.LinkHub
import io.github.pathgao.openride.hub.PluginsHub
import io.github.pathgao.openride.link.Feature
import io.github.pathgao.openride.settings.AmapKeyStore
import io.github.pathgao.openride.link.Settings
import io.github.pathgao.openride.link.UnitSystem
import io.github.pathgao.openride.ui.components.Choice
import io.github.pathgao.openride.ui.components.EmptyState
import io.github.pathgao.openride.ui.components.ListRow
import io.github.pathgao.openride.ui.components.Note
import io.github.pathgao.openride.ui.components.ProgressBar
import io.github.pathgao.openride.ui.components.RowValue
import io.github.pathgao.openride.ui.components.SectionCard
import io.github.pathgao.openride.ui.components.SegmentedChoice
import io.github.pathgao.openride.ui.components.Stat
import io.github.pathgao.openride.ui.components.glow
import io.github.pathgao.openride.ui.components.StatusBadge
import io.github.pathgao.openride.ui.components.TileGrid
import io.github.pathgao.openride.ui.components.TileSize
import io.github.pathgao.openride.ui.components.Tone

/**
 * App 设置（首页右上角齿轮，docs/design/app.md F8）。单位、体重、FTP 存在码表 Settings 里（以码表为准），
 * 这里显示码表推来的值，改动走 SetSettings；账号、地图、插件是手机自己的。
 */
@Composable
fun AppSettingsScreen(nav: Nav) {
    val st by LinkHub.state.collectAsStateWithLifecycle()
    val plugins by PluginsHub.list.collectAsStateWithLifecycle()
    val amap by AmapKeyStore.keys.collectAsStateWithLifecycle()
    val s = st.settings
    val editable = st.has(Feature.FEATURE_SETTINGS) && s != null && !st.saving
    SubPage("设置", nav::back) {
        SectionCard("资料与单位") {
            if (s == null) Note("连上码表后显示。单位、体重、FTP 存在码表上", icon = OrIcons.Device)
            else {
                if (!editable) Note("码表未连接，下面是上次读到的值", icon = OrIcons.Offline)
                SegmentedChoice(listOf(Choice(UnitSystem.UNIT_METRIC, "公制 km"), Choice(UnitSystem.UNIT_IMPERIAL, "英制 mi")), s.units,
                    Modifier.padding(vertical = 8.dp), enabled = editable) { LinkHub.setSettings(Settings.newBuilder().setUnits(it).build()) }
                ListRow("体重", icon = OrIcons.Weight) { ProfileValue(if (s.userWeightG > 0) "%.1f kg".format(s.userWeightG / 1000.0) else null) }
                ListRow("FTP", icon = OrIcons.Power) { ProfileValue(if (s.userFtpW > 0) "${s.userFtpW} W" else null) }
                ListRow("最大心率", icon = OrIcons.Heart) { ProfileValue(if (s.userMaxHrBpm > 0) "${s.userMaxHrBpm} bpm" else null) }
            }
        }
        SectionCard("账号与同步") {
            ListRow("Strava", icon = OrIcons.Upload, subtitle = "自己注册的 Strava API 应用", onClick = {}) { StatusBadge("未连接", Tone.NEUTRAL, icon = OrIcons.Link) }
            ListRow("intervals.icu", icon = OrIcons.Upload, subtitle = "填个人 API Key", onClick = {}) { StatusBadge("未连接", Tone.NEUTRAL, icon = OrIcons.Link) }
            Note("骑行记录下载完后自动上传到已连接的平台", icon = OrIcons.Sync)
        }
        SectionCard("地图") {
            ListRow("默认地图", icon = OrIcons.Layers) { RowValue(if (BuildConfig.FLAVOR == "full") "高德" else "OSM") }
            if (BuildConfig.FLAVOR == "full") ListRow("高德 Key", icon = OrIcons.Key,
                subtitle = "填自己申请的 Key，加密保存在本机", onClick = { nav.open(Page.AmapKey) }) {
                when {
                    !amap.configured -> StatusBadge("未填", Tone.WARN)
                    !amap.consented -> StatusBadge("未同意隐私", Tone.WARN)
                    amap.sdkFromBuild -> StatusBadge("构建配置", Tone.OK)
                    else -> StatusBadge("已填写", Tone.OK)
                }
            }
            ListRow("离线地图", icon = OrIcons.OfflineMap, onClick = { nav.open(Page.OfflineMaps) })
        }
        SectionCard("扩展") {
            ListRow("插件", icon = OrIcons.Plugin, onClick = { nav.open(Page.Plugins) }) { RowValue("${plugins.size} 个") }
            ListRow("AI 教练", icon = OrIcons.Coach, onClick = { nav.open(Page.Coach) })
        }
        SectionCard("开发者") {
            ListRow("录骑行数据", icon = OrIcons.Code, subtitle = "给固件模拟器回放", onClick = { nav.open(Page.Recorder) })
        }
        if (st.session != Session.State.READY) Note("真码表连接还没接；现在只有手机骑行记录", icon = OrIcons.Info)
    }
}

/** 资料项的值：没填时是「未填」徽章 */
@Composable
private fun ProfileValue(v: String?) = if (v != null) RowValue(v) else StatusBadge("未填", Tone.NEUTRAL)

/** AI 教练（F7）：真实记录和功率数据还没接，先如实显示数据不足，不摆演示数字 */
@Composable
fun CoachScreen(nav: Nav) {
    SubPage("AI 教练", nav::back) {
        EmptyState("数据还不够", Modifier.padding(top = 40.dp), icon = OrIcons.Coach,
            body = "至少要有几次带功率的真实骑行记录，才能估计 CP/W′ 和给出训练建议")
        Note("手机骑行记录目前只存 CSV，还没有功率和心率数据；码表同步和 Health Connect 也没接", icon = OrIcons.Info)
    }
}
