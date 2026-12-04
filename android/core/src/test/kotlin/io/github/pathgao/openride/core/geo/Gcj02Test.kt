package io.github.pathgao.openride.core.geo

import kotlin.math.abs
import kotlin.test.Test
import kotlin.test.assertTrue

class Gcj02Test {
    @Test
    fun roundTripIsClose() {
        val lat = 31.2304
        val lon = 121.4737
        val (gLat, gLon) = Gcj02.wgs84ToGcj02(lat, lon)
        val (wLat, wLon) = Gcj02.gcj02ToWgs84(gLat, gLon)
        assertTrue(abs(wLat - lat) < 1e-5, "lat $wLat vs $lat")
        assertTrue(abs(wLon - lon) < 1e-5, "lon $wLon vs $lon")
    }

    @Test
    fun outsideChinaIsIdentity() {
        val (lat, lon) = Gcj02.wgs84ToGcj02(48.85, 2.35)
        assertTrue(lat == 48.85 && lon == 2.35)
    }
}
