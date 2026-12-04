package io.github.pathgao.openride.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import io.github.pathgao.openride.core.ride.PhoneRideMetrics

/** `foss` 变体不带高德：地图页如实说不可用，不画假地图 */
@Composable
fun RidingMapPage(m: PhoneRideMetrics, modifier: Modifier = Modifier) {
    Box(modifier.fillMaxSize().background(or.block), Alignment.Center) {
        Text("foss 包没有高德地图；请安装 full 包并在设置里填 Android SDK Key", Modifier.padding(24.dp), fontSize = 13.sp, color = or.ink2)
    }
}
