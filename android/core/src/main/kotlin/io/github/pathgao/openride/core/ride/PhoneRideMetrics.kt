package io.github.pathgao.openride.core.ride

import kotlin.math.asin
import kotlin.math.cos
import kotlin.math.sin
import kotlin.math.sqrt

/** 一次定位点。速度可能缺失；精度差于阈值时不累计距离（ANDROID 第 19 节） */
data class RidePoint(val lat: Double, val lon: Double, val speedMps: Float? = null, val accuracyM: Float? = null)

/**
 * 手机码表模式的实时数据。纯 JVM，便于在 PC 上测距离累计和抖动过滤。
 * 时间由服务按 elapsedRealtime 推进，这里只保存结果。
 */
data class PhoneRideMetrics(
    val distanceM: Double = 0.0,
    val speedMps: Float = 0f,
    val elapsedSec: Int = 0,
    val movingSec: Int = 0,
    val lat: Double? = null,
    val lon: Double? = null,
) {
    val speedKmh: Float get() = speedMps * 3.6f
    val distanceKm: Double get() = distanceM / 1000.0
    val avgSpeedKmh: Float get() = if (movingSec > 0) (distanceM / movingSec * 3.6).toFloat() else 0f

    /**
     * 加入一个新定位点。距离只在精度可接受、且相对上一点移动超过 [minMoveM] 时累计，
     * 避免站着不动时 GPS 抖动把里程刷上去。精度差时仍更新速度，但不动距离。
     */
    fun withPoint(previous: RidePoint?, point: RidePoint, minMoveM: Double = 1.5, maxAccuracyM: Float = 50f, maxJumpM: Double = 300.0): PhoneRideMetrics {
        val speed = point.speedMps?.takeIf { it > 0.3f } ?: speedMps
        val here = copy(lat = point.lat, lon = point.lon)
        if (point.accuracyM != null && point.accuracyM > maxAccuracyM) return here.copy(speedMps = speed)
        if (previous == null) return here.copy(speedMps = speed)
        val delta = distanceM(previous.lat, previous.lon, point.lat, point.lon)
        // 定位从旧位置/基站跳过来时不要把这 1000 km 记进里程；下一点开始正常累计
        if (delta > maxJumpM) return here.copy(speedMps = speed)
        return if (delta < minMoveM) here.copy(speedMps = speed) else here.copy(distanceM = distanceM + delta, speedMps = speed)
    }

    companion object {
        private const val EARTH_M = 6_371_008.8

        /** Haversine，米 */
        fun distanceM(lat1: Double, lon1: Double, lat2: Double, lon2: Double): Double {
            val p1 = Math.toRadians(lat1)
            val p2 = Math.toRadians(lat2)
            val dp = p2 - p1
            val dl = Math.toRadians(lon2 - lon1)
            val a = sin(dp / 2) * sin(dp / 2) + cos(p1) * cos(p2) * sin(dl / 2) * sin(dl / 2)
            return 2 * EARTH_M * asin(sqrt(a))
        }
    }
}
