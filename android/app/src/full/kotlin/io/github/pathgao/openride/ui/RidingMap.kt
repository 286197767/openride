package io.github.pathgao.openride.ui

import android.os.Bundle
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.viewinterop.AndroidView
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import kotlinx.coroutines.delay
import com.amap.api.maps.CameraUpdateFactory
import com.amap.api.maps.MapView
import com.amap.api.maps.model.LatLng
import com.amap.api.maps.model.Marker
import com.amap.api.maps.model.MarkerOptions
import io.github.pathgao.openride.core.geo.Gcj02
import io.github.pathgao.openride.core.ride.PhoneRideMetrics
import io.github.pathgao.openride.settings.AmapKeyStore

/**
 * 骑行地图（full）：高德 MapView，双指/自带 +/- 缩放，首个定位点到达后居中。
 * 高德坐标是 GCJ-02，手机 GNSS 是 WGS-84，转换只在 core/geo 做。
 *
 * 建视图前等半秒：转屏时窗口正在重排，这时候起 GL 表面会和首帧抢渲染线程（模拟器软件 GL 上直接卡死），
 * 等这一帧过去再建就顺了。真的没画出来（高德里 `GLMapEngine` 为 null 的 NPE、网络抖动）就换一个实例重来一次。
 */
@Composable
fun RidingMapPage(m: PhoneRideMetrics, modifier: Modifier = Modifier) {
    val ctx = LocalContext.current
    val keys by AmapKeyStore.keys.collectAsStateWithLifecycle()
    if (!keys.usable) {
        Box(modifier.fillMaxSize().background(or.block), Alignment.Center) {
            Text("高德地图需要 full 包，并在「设置 › 高德 Key」填 Android 平台 SDK Key", Modifier.padding(24.dp), fontSize = 13.sp, color = or.ink2)
        }
        return
    }

    var settled by remember { mutableStateOf(false) }
    var attempt by remember { mutableStateOf(0) }
    LaunchedEffect(attempt) {
        settled = false
        delay(500)
        settled = true
    }
    if (!settled) {
        Box(modifier.fillMaxSize().background(or.block))
        return
    }

    val mapView = remember(attempt) {
        runCatching { MapView(ctx).apply { onCreate(Bundle()) } }.getOrNull()
    }
    if (mapView == null) {
        Box(modifier.fillMaxSize().background(or.block), Alignment.Center) {
            Text("高德地图初始化失败：检查 Key 是否是 Android 平台 SDK Key，或当前设备 ABI 不支持", Modifier.padding(24.dp), fontSize = 13.sp, color = or.ink2)
        }
        return
    }
    var marker by remember(attempt) { mutableStateOf<Marker?>(null) }
    var centered by remember(attempt) { mutableStateOf(false) }
    var loaded by remember(attempt) { mutableStateOf(false) }
    var hint by remember(attempt) { mutableStateOf(false) }
    LaunchedEffect(attempt) {
        delay(6_000)
        if (!loaded) {
            if (mapView.map != null) loaded = true else if (attempt < 1) attempt++ else hint = true
        }
    }

    LaunchedEffect(attempt, m.lat, m.lon) {
        val lat = m.lat ?: return@LaunchedEffect
        val lon = m.lon ?: return@LaunchedEffect
        val (gLat, gLon) = Gcj02.wgs84ToGcj02(lat, lon)
        val p = LatLng(gLat, gLon)
        val mk = marker ?: mapView.map?.addMarker(MarkerOptions().position(p).title("我的位置"))?.also { marker = it }
        mk?.position = p
        if (!centered) {
            mapView.map?.moveCamera(CameraUpdateFactory.newLatLngZoom(p, 17f))
            centered = true
        }
    }

    DisposableEffect(attempt) {
        mapView.onResume()
        mapView.map?.setOnMapLoadedListener { loaded = true; hint = false }
        mapView.map?.uiSettings?.apply {
            isZoomControlsEnabled = true
            isZoomGesturesEnabled = true
            isScrollGesturesEnabled = true
            isScaleControlsEnabled = true
            isMyLocationButtonEnabled = false
        }
        onDispose {
            mapView.onPause()
            mapView.onDestroy()
        }
    }

    Box(modifier.fillMaxSize()) {
        AndroidView(factory = { mapView }, modifier = Modifier.fillMaxSize())
        if (hint) Text(
            "地图没能启动，点这里重试\nKey 或这台设备不支持时会这样",
            Modifier.align(Alignment.TopCenter).padding(8.dp).clip(RoundedCornerShape(6.dp)).background(or.bg.copy(alpha = .95f))
                .clickable { hint = false; attempt++ }.padding(8.dp),
            fontSize = 11.sp, color = or.err,
        )
    }
}
