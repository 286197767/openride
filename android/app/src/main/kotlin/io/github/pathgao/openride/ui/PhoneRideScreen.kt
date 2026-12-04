package io.github.pathgao.openride.ui

import android.Manifest
import android.content.pm.PackageManager
import android.content.res.Configuration
import android.os.Build
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.pager.HorizontalPager
import androidx.compose.foundation.pager.rememberPagerState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.platform.LocalView
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.core.content.ContextCompat
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import io.github.pathgao.openride.core.ride.PhoneRide
import io.github.pathgao.openride.core.ride.PhoneRideMetrics
import io.github.pathgao.openride.core.ride.PhoneRide.Event
import io.github.pathgao.openride.core.ride.PhoneRide.Gps
import io.github.pathgao.openride.core.ride.PhoneRide.State
import io.github.pathgao.openride.hub.PhoneRideHub
import io.github.pathgao.openride.hub.PlanHub
import io.github.pathgao.openride.ride.PhoneRideService
import io.github.pathgao.openride.ui.components.ActionButton
import io.github.pathgao.openride.ui.components.ActionDock
import io.github.pathgao.openride.ui.components.Banner
import io.github.pathgao.openride.ui.components.BannerAction
import io.github.pathgao.openride.ui.components.BannerKind
import io.github.pathgao.openride.ui.components.BigAction
import io.github.pathgao.openride.ui.components.ButtonKind
import io.github.pathgao.openride.ui.components.EmptyState
import io.github.pathgao.openride.ui.components.ListRow
import io.github.pathgao.openride.ui.components.Note
import io.github.pathgao.openride.ui.components.ProgressRing
import io.github.pathgao.openride.ui.components.SectionCard
import io.github.pathgao.openride.ui.components.Stat
import io.github.pathgao.openride.ui.components.StatTile
import io.github.pathgao.openride.ui.components.StatusBadge
import io.github.pathgao.openride.ui.components.TileGrid
import io.github.pathgao.openride.ui.components.TileSize
import io.github.pathgao.openride.ui.components.Tone
import io.github.pathgao.openride.ui.components.glow

/**
 * 手机码表模式（docs/design/app.md F9）：没有码表时用手机记录。竖屏数据页版式和码表一样（白天 C、夜间 B），左右切页；
 * 横屏是骑行台式的三栏（速度、数据、地图），转屏不需要回桌面。
 * 定位和保存由 PhoneRideService 读 GNSS 写 CSV；蓝牙传感器还没接（ANDROID 第 19 节）。
 */
@Composable
fun PhoneRideScreen(nav: Nav) {
    val r by PhoneRideHub.ride.collectAsStateWithLifecycle()
    val m by PhoneRideHub.metrics.collectAsStateWithLifecycle()
    if (r.state == State.IDLE) Setup(nav, r, m) else Riding(nav, r, m)
}

@Composable
private fun Setup(nav: Nav, r: PhoneRide, m: PhoneRideMetrics) {
    val plan by PlanHub.plan.collectAsStateWithLifecycle()
    val error by PhoneRideHub.error.collectAsStateWithLifecycle()
    val ctx = LocalContext.current
    var permissionError by remember { mutableStateOf<String?>(null) }

    fun begin() {
        val problem = PhoneRideService.gpsProblem(ctx)
        if (problem != null) { permissionError = problem; return }
        PhoneRideHub.send(Event.Start)
    }

    val ask = rememberLauncherForActivityResult(ActivityResultContracts.RequestMultiplePermissions()) { result ->
        if (result[Manifest.permission.ACCESS_FINE_LOCATION] == true) begin()
        else permissionError = "需要精确定位权限才能记录骑行"
    }

    fun requestStart() {
        permissionError = null
        val fine = ContextCompat.checkSelfPermission(ctx, Manifest.permission.ACCESS_FINE_LOCATION) == PackageManager.PERMISSION_GRANTED
        if (fine) begin() else ask.launch(buildList {
            add(Manifest.permission.ACCESS_FINE_LOCATION)
            if (Build.VERSION.SDK_INT >= 33) add(Manifest.permission.POST_NOTIFICATIONS)
        }.toTypedArray())
    }

    SubPage("用手机骑", nav::back) {
        Note("手机临时当码表：用手机定位，记录进本机的 CSV。蓝牙传感器和 FIT 还没接", icon = OrIcons.Phone)
        (error ?: permissionError)?.let { Banner(it, BannerKind.ERROR) }
        SectionCard("传感器 · 手机直连蓝牙") {
            ListRow("心率带", icon = OrIcons.Heart, subtitle = "蓝牙心率服务 0x180D", chevron = false, onClick = {}) { StatusBadge("未连接", Tone.NEUTRAL) }
            ListRow("功率计", icon = OrIcons.Power, subtitle = "蓝牙功率服务 0x1818", chevron = false, onClick = {}) { StatusBadge("未连接", Tone.NEUTRAL) }
            ListRow("速度踏频", icon = OrIcons.Cadence, subtitle = "蓝牙速度踏频 0x1816", chevron = false, onClick = {}) { StatusBadge("未连接", Tone.NEUTRAL) }
            Note("蓝牙传感器直连还没接，目前只记录手机 GNSS", icon = OrIcons.Info)
        }
        SectionCard("耗电") {
            ListRow("省电模式", icon = OrIcons.Battery, subtitle = "定位 3 秒一次、不常亮、不画地图，约省 30%") {
                Switch(r.powerSave, { PhoneRideHub.send(Event.PowerSave(it)) })
            }
            Note("锁屏照常记录。国产系统要在电池设置里允许后台运行")
        }
        if (plan.navigating) Banner("会接着当前的导航：转向用手机语音播报。路线本身还是演示数据", BannerKind.ROAD)
        ActionButton("开始记录", { requestStart() }, Modifier.fillMaxWidth(), icon = OrIcons.Play, large = true)
    }
}

@Composable
private fun Riding(nav: Nav, r: PhoneRide, m: PhoneRideMetrics) {
    var ending by remember { mutableStateOf(false) }
    val view = LocalView.current
    val landscape = LocalConfiguration.current.orientation == Configuration.ORIENTATION_LANDSCAPE
    // 记录中且没开省电时保持亮屏（像码表一样随时能看）
    DisposableEffect(r.state, r.powerSave) {
        view.keepScreenOn = r.state == State.RECORDING && !r.powerSave
        onDispose { view.keepScreenOn = false }
    }
    Column(Modifier.fillMaxSize().background(or.bg)) {
        StatusBar(r, m.elapsedSec, onBack = nav::back)
        Column(Modifier.padding(horizontal = 12.dp).padding(top = 8.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            if (r.recovered) Banner("App 被系统关掉过，已从上次保存的位置接着记录", BannerKind.INFO) { BannerAction("知道了", or.ink) { PhoneRideHub.send(Event.DismissRecovered) } }
            if (r.devicePrompt == PhoneRide.DevicePrompt.OFFER) Banner("码表连上了。切回码表记录？手机这段会单独保存", BannerKind.INFO) {
                Row {
                    BannerAction("不再提示", or.ink2) { PhoneRideHub.send(Event.DismissDevicePrompt) }
                    BannerAction("切回码表", or.ink) { PhoneRideHub.send(Event.Stop) }
                }
            }
            if (r.active && r.state != State.ACQUIRING && r.gps == Gps.NONE) Banner("没有 GPS 信号：距离和速度暂停累计，到开阔处自动恢复", BannerKind.WARN)
            if (r.lostSensors.isNotEmpty()) Banner("${r.lostSensors.joinToString("、")}断开了，正在重连", BannerKind.ERROR)
            if (r.batteryLow) Banner("手机电量低于 ${PhoneRide.LOW_BATTERY}%", BannerKind.WARN) {
                if (!r.powerSave) BannerAction("开省电模式", or.onWarn) { PhoneRideHub.send(Event.PowerSave(true)) }
            }
        }
        Box(Modifier.weight(1f)) {
            when (r.state) {
                State.ACQUIRING -> Center { EmptyState("正在定位…", body = "到开阔处等几秒。也可以先开始，定位到了再算距离", art = { ProgressRing(null, size = 80.dp, stroke = 5.dp) { Icon(OrIcons.Location, null, Modifier.size(32.dp), tint = or.ink) } }) }
                State.SAVING -> Center { EmptyState("正在保存", body = "写入 CSV（FIT 还没接）", art = { ProgressRing(null, size = 80.dp, stroke = 5.dp) }) }
                State.SAVED -> Center {
                    EmptyState("已保存", icon = OrIcons.Ok, iconTint = or.ok, body = "CSV 在手机的 Android/data/io.github.pathgao.openride/files/rides 里")
                    TileGrid(listOf(Stat(hms(m.elapsedSec), "", "骑行时间", OrIcons.Timer), Stat("%.2f".format(m.distanceKm), "km", "距离", OrIcons.Distance)), Modifier.padding(horizontal = 16.dp))
                }
                State.SAVE_FAILED -> Center { EmptyState("没有保存成功", icon = OrIcons.Error, iconTint = or.err, body = "手机空间可能不够。已写入的 CSV 不会被删除") }
                else -> if (landscape) LandscapePages(r, m) else Pages(r, m)
            }
        }
        Controls(r, landscape, onEnd = { ending = true }, onDone = { PhoneRideHub.send(Event.Done); nav.back(); nav.go(Tab.HISTORY) })
    }
    if (ending) AlertDialog(onDismissRequest = { ending = false }, title = { Text("结束这次骑行？") }, text = { Text("结束后直接保存，可以在「记录」里删除。") },
        confirmButton = { TextButton(onClick = { ending = false; PhoneRideHub.send(Event.Stop) }) { Text("结束并保存", color = or.ink, fontWeight = FontWeight.Bold) } },
        dismissButton = { TextButton(onClick = { ending = false }) { Text("继续骑", color = or.ink) } })
}

@Composable
private fun Center(content: @Composable () -> Unit) {
    Column(Modifier.fillMaxSize().padding(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp, Alignment.CenterVertically)) { content() }
}

/** 顶部状态条：白天是 C 的黑色页眉，夜间深色。记录状态和 GPS 都是徽章 */
@Composable
private fun StatusBar(r: PhoneRide, elapsed: Int, onBack: () -> Unit) {
    StatusBarIcons(darkIcons = false)
    Row(Modifier.fillMaxWidth().background(or.header).statusBarsPadding().height(56.dp).padding(end = 12.dp), verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(8.dp)) {
        IconButton(onClick = onBack) { Icon(OrIcons.Back, "返回", tint = or.onHeader) }
        when (r.state) {
            State.RECORDING -> StatusBadge("REC", Tone.ERROR, icon = OrIcons.Record)
            State.PAUSED -> StatusBadge("已暂停", Tone.NEUTRAL, icon = OrIcons.Pause)
            State.ACQUIRING -> StatusBadge("定位中", Tone.INFO, icon = OrIcons.Location)
            else -> Unit
        }
        Text(hms(elapsed), Modifier.weight(1f), style = Numeric, fontSize = 22.sp, color = or.onHeader)
        when (r.gps) {
            Gps.OK -> StatusBadge("GPS", Tone.OK, icon = OrIcons.Location)
            Gps.WEAK -> StatusBadge("GPS 弱", Tone.WARN, icon = OrIcons.Location)
            Gps.NONE -> StatusBadge("无 GPS", Tone.ERROR, icon = OrIcons.Location)
        }
        Icon(OrIcons.Phone, "手机记录", Modifier.size(20.dp), tint = or.onHeader2)
    }
}

/** 数据页：和码表一样的格子（白天整格区间色、夜间深色块橙色读数），左右切页；最后一页是地图 */
@Composable
private fun Pages(r: PhoneRide, m: PhoneRideMetrics) {
    val pages = if (r.powerSave) 2 else 3
    val pager = rememberPagerState { pages }
    val noGps = r.gps == Gps.NONE
    val speed = Stat(if (noGps) "--" else "%.1f".format(m.speedKmh), "km/h", "速度", OrIcons.Speed, glow = true, stale = noGps)
    val dist = Stat("%.2f".format(m.distanceKm), "km", "距离", OrIcons.Distance, glow = true)
    val time = Stat(hms(m.elapsedSec), "", "骑行时间", OrIcons.Timer, glow = true)
    val hr = Stat("--", "bpm", "心率", OrIcons.Heart, stale = true)
    Column(Modifier.fillMaxSize().padding(12.dp)) {
        HorizontalPager(pager, Modifier.weight(1f), pageSpacing = 12.dp) { i ->
            when (i) {
                0 -> Column(verticalArrangement = Arrangement.spacedBy(or.tileGap)) {
                    StatTile(speed, Modifier.fillMaxWidth().height(150.dp), TileSize.L)
                    TileGrid(listOf(dist, time, hr, Stat("--", "rpm", "踏频", OrIcons.Cadence, stale = true),
                        Stat("--", "m", "爬升", OrIcons.Ascent, stale = true), Stat(if (m.movingSec > 0) "%.1f".format(m.avgSpeedKmh) else "--", "km/h", "均速", OrIcons.Speed, stale = m.movingSec == 0)), size = TileSize.L, minHeight = 110.dp)
                }
                1 -> Column(verticalArrangement = Arrangement.spacedBy(or.tileGap)) {
                    listOf(hr, dist, time).forEach { StatTile(it, Modifier.fillMaxWidth().height(170.dp), TileSize.L) }
                }
                else -> Box(Modifier.fillMaxSize().clip(RoundedCornerShape(or.radius))) {
                    RidingMapPage(m, Modifier.fillMaxSize())
                }
            }
        }
        Row(Modifier.fillMaxWidth().padding(top = 8.dp), horizontalArrangement = Arrangement.Center, verticalAlignment = Alignment.CenterVertically) {
            repeat(pages) { i -> Box(Modifier.padding(3.dp).size(if (pager.currentPage == i) 18.dp else 6.dp, 6.dp).clip(CircleShape).background(if (pager.currentPage == i) or.ink else or.line)) }
        }
    }
}

/**
 * 横屏：左边一块大速度，中间 2×2 距离/时间/心率/均速，右边地图（省电模式不画地图，两块自动铺开）。
 * 竖屏的左右切页在横屏没有意义——一屏放得下，转屏即用。
 */
@Composable
private fun LandscapePages(r: PhoneRide, m: PhoneRideMetrics) {
    val noGps = r.gps == Gps.NONE
    val speed = Stat(if (noGps) "--" else "%.1f".format(m.speedKmh), "km/h", "速度", OrIcons.Speed, glow = true, stale = noGps)
    val avgStale = m.movingSec == 0
    Row(Modifier.fillMaxSize().padding(10.dp), horizontalArrangement = Arrangement.spacedBy(10.dp)) {
        SpeedPanel(speed, Modifier.weight(1.1f).fillMaxHeight())
        Column(Modifier.weight(1f).fillMaxHeight(), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Row(Modifier.weight(1f), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                LandscapeStat("距离", "%.2f".format(m.distanceKm), "km", OrIcons.Distance, Modifier.weight(1f).fillMaxHeight())
                LandscapeStat("骑行时间", hms(m.elapsedSec), "", OrIcons.Timer, Modifier.weight(1f).fillMaxHeight())
            }
            Row(Modifier.weight(1f), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                LandscapeStat("心率", "--", "bpm", OrIcons.Heart, Modifier.weight(1f).fillMaxHeight(), stale = true)
                LandscapeStat("均速", if (avgStale) "--" else "%.1f".format(m.avgSpeedKmh), "km/h", OrIcons.Speed, Modifier.weight(1f).fillMaxHeight(), stale = avgStale)
            }
        }
        if (!r.powerSave) Box(Modifier.weight(1.35f).fillMaxHeight().clip(RoundedCornerShape(or.radius))) {
            RidingMapPage(m, Modifier.fillMaxSize())
        }
    }
}

/** 横屏左侧的主读数：和码表一样，速度是唯一用大字号顶满的格子 */
@Composable
private fun SpeedPanel(s: Stat, modifier: Modifier = Modifier) {
    val shape = RoundedCornerShape(or.tileRadius)
    val day = !or.dark
    Column(modifier.clip(shape).background(if (day) or.bg else or.block)
        .then(if (day) Modifier.border(1.dp, or.line, shape) else Modifier)
        .padding(horizontal = 14.dp, vertical = 10.dp)) {
        Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
            s.icon?.let { Icon(it, null, Modifier.padding(end = 4.dp).size(16.dp), tint = or.ink2) }
            Text(s.label, Modifier.weight(1f), fontSize = 13.sp, color = or.ink2, maxLines = 1)
            Text(s.unit, fontSize = 13.sp, color = or.ink2, maxLines = 1)
        }
        Box(Modifier.fillMaxWidth().weight(1f), contentAlignment = Alignment.Center) {
            Text(s.value, style = Numeric.copy(shadow = if (!day && !s.stale) glow() else null), fontSize = 76.sp,
                color = when { s.stale -> or.ink2; !day -> or.road; else -> or.ink }, maxLines = 1)
        }
    }
}

/** 横屏中间的紧凑指标格：小标签 + 读数，字号跟着格子高度走，不靠 StatTile 的固定大字号 */
@Composable
private fun LandscapeStat(label: String, value: String, unit: String, icon: ImageVector,
                          modifier: Modifier = Modifier, stale: Boolean = false) {
    val shape = RoundedCornerShape(or.tileRadius)
    val day = !or.dark
    Column(modifier.clip(shape).background(if (day) or.bg else or.block)
        .then(if (day) Modifier.border(1.dp, or.line, shape) else Modifier)
        .padding(horizontal = 10.dp, vertical = 8.dp), verticalArrangement = Arrangement.Center) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Icon(icon, null, Modifier.padding(end = 4.dp).size(13.dp), tint = or.ink2)
            Text(label, fontSize = 12.sp, color = or.ink2, maxLines = 1, overflow = TextOverflow.Ellipsis)
        }
        Spacer(Modifier.height(2.dp))
        Row(verticalAlignment = Alignment.Bottom) {
            Text(value, style = Numeric, fontSize = 30.sp, color = if (stale) or.ink2 else or.ink, maxLines = 1)
            if (unit.isNotEmpty()) Text(" $unit", fontSize = 11.sp, color = or.ink2, modifier = Modifier.padding(bottom = 4.dp), maxLines = 1)
        }
    }
}

/**
 * 拇指区：竖屏用大号圆形操作；横屏屏幕只有 390dp 高，圆按钮加文字要吃掉一半，改成一排紧凑胶囊放在右下角。
 */
@Composable
private fun Controls(r: PhoneRide, landscape: Boolean, onEnd: () -> Unit, onDone: () -> Unit) {
    val pad = Modifier.fillMaxWidth().navigationBarsPadding().padding(horizontal = 16.dp, vertical = if (landscape) 6.dp else 8.dp)
    if (landscape) {
        Row(pad, horizontalArrangement = Arrangement.spacedBy(10.dp, Alignment.End), verticalAlignment = Alignment.CenterVertically) {
            when (r.state) {
                State.ACQUIRING -> {
                    ActionButton("取消", { PhoneRideHub.send(Event.Stop) }, icon = OrIcons.Close, kind = ButtonKind.OUTLINE)
                    ActionButton("先开始", { PhoneRideHub.send(Event.StartWithoutFix) }, icon = OrIcons.Play)
                }
                State.RECORDING -> {
                    ActionButton("结束", onEnd, icon = OrIcons.Stop, kind = ButtonKind.OUTLINE)
                    ActionButton("暂停", { PhoneRideHub.send(Event.Pause) }, icon = OrIcons.Pause)
                }
                State.PAUSED -> {
                    ActionButton("结束", onEnd, icon = OrIcons.Stop, kind = ButtonKind.OUTLINE)
                    ActionButton("继续", { PhoneRideHub.send(Event.Resume) }, icon = OrIcons.Play)
                }
                State.SAVED -> ActionButton("看这次骑行", onDone, icon = OrIcons.History, large = true)
                State.SAVE_FAILED -> ActionButton("再保存一次", { PhoneRideHub.send(Event.RetrySave) }, icon = OrIcons.Refresh, large = true)
                else -> Unit
            }
        }
        return
    }
    Box(pad) {
        when (r.state) {
            State.ACQUIRING -> ActionDock(Modifier.fillMaxWidth()) {
                BigAction(OrIcons.Close, "取消", { PhoneRideHub.send(Event.Stop) }, kind = ButtonKind.OUTLINE)
                BigAction(OrIcons.Play, "先开始", { PhoneRideHub.send(Event.StartWithoutFix) })
            }
            State.RECORDING -> ActionDock(Modifier.fillMaxWidth()) {
                BigAction(OrIcons.Stop, "结束", onEnd, kind = ButtonKind.OUTLINE)
                BigAction(OrIcons.Pause, "暂停", { PhoneRideHub.send(Event.Pause) }, size = 80)
            }
            State.PAUSED -> ActionDock(Modifier.fillMaxWidth()) {
                BigAction(OrIcons.Stop, "结束", onEnd, kind = ButtonKind.OUTLINE)
                BigAction(OrIcons.Play, "继续", { PhoneRideHub.send(Event.Resume) }, size = 80)
            }
            State.SAVED -> ActionButton("看这次骑行", onDone, Modifier.fillMaxWidth(), icon = OrIcons.History, large = true)
            State.SAVE_FAILED -> ActionButton("再保存一次", { PhoneRideHub.send(Event.RetrySave) }, Modifier.fillMaxWidth(), icon = OrIcons.Refresh, large = true)
            else -> Unit
        }
    }
}
