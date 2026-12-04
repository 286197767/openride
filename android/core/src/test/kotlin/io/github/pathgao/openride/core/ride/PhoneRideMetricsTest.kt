package io.github.pathgao.openride.core.ride

import kotlin.math.abs
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertTrue

class PhoneRideMetricsTest {
    @Test
    fun haversineMatchesAKnownDistance() {
        // 赤道上 0.001° 经度约 111.19 m
        val d = PhoneRideMetrics.distanceM(0.0, 0.0, 0.0, 0.001)
        assertTrue(abs(d - 111.19) < 0.5, "got $d")
    }

    @Test
    fun firstPointDoesNotAddDistance() {
        val m = PhoneRideMetrics().withPoint(null, RidePoint(31.0, 121.0, 5f, 5f))
        assertEquals(0.0, m.distanceM)
        assertEquals(5f, m.speedMps)
    }

    @Test
    fun jitterBelowOneAndAHalfMetresIsIgnored() {
        val a = RidePoint(31.0, 121.0)
        val b = RidePoint(31.000005, 121.0) // 约 0.55 m
        val m = PhoneRideMetrics().withPoint(a, b)
        assertEquals(0.0, m.distanceM)
    }

    @Test
    fun aRealMoveAccumulates() {
        val a = RidePoint(31.0, 121.0)
        val b = RidePoint(31.0001, 121.0) // 约 11.1 m
        val m = PhoneRideMetrics().withPoint(a, b)
        assertTrue(m.distanceM in 10.0..12.5, "got ${m.distanceM}")
    }

    @Test
    fun poorAccuracyDoesNotMoveDistance() {
        val a = RidePoint(31.0, 121.0)
        val b = RidePoint(31.001, 121.0, accuracyM = 80f)
        val m = PhoneRideMetrics().withPoint(a, b)
        assertEquals(0.0, m.distanceM)
    }

    @Test
    fun aHugeRelocationIsNotAddedToDistance() {
        val mountainView = RidePoint(37.42, -122.08)
        val shenzhen = RidePoint(22.54, 114.05)
        val m = PhoneRideMetrics().withPoint(mountainView, shenzhen)
        assertEquals(0.0, m.distanceM)
    }

    @Test
    fun averageSpeedUsesMovingTime() {
        val m = PhoneRideMetrics(distanceM = 1000.0, movingSec = 200)
        assertEquals(18f, m.avgSpeedKmh)
    }
}
