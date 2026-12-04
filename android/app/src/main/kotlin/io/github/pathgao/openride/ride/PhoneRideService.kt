package io.github.pathgao.openride.ride

import android.Manifest
import android.annotation.SuppressLint
import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.content.pm.ServiceInfo
import android.location.Location
import android.location.LocationListener
import android.location.LocationManager
import android.os.Build
import android.os.Bundle
import android.os.HandlerThread
import android.os.IBinder
import android.os.PowerManager
import android.os.SystemClock
import io.github.pathgao.openride.MainActivity
import io.github.pathgao.openride.core.ride.PhoneRide
import io.github.pathgao.openride.core.ride.PhoneRideMetrics
import io.github.pathgao.openride.core.ride.RidePoint
import io.github.pathgao.openride.hub.PhoneRideHub
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import kotlinx.coroutines.delay
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import java.io.BufferedWriter
import java.io.File
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

/**
 * 手机码表模式的真实记录服务（ANDROID 第 19 节）。
 *
 * 只做已经能确定的部分：真实 GNSS、速度、距离、时间，以及每点一行 CSV。蓝牙传感器、FIT、
 * 被杀后的完整恢复还没接；那些在 ANDROID 第 19 节里仍标为待做。
 *
 * 状态仍然由 `core/ride/PhoneRide` 状态机裁决，本服务只是驱动它：[PhoneRideHub] 是唯一的状态持有者，
 * 界面和服务都经它读写，避免两份状态。
 */
class PhoneRideService : Service() {
    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.Main.immediate)
    private val locationThread = HandlerThread("phone-ride-location").apply { start() }
    private val locationHandler = android.os.Handler(locationThread.looper)

    private var running = false
    private var metrics = PhoneRideMetrics()
    private var lastPoint: RidePoint? = null
    private var lastLocation: Location? = null
    private var lastFixMs = 0L
    private var lastFixElapsedMs = 0L
    private var speedWindowStartMs = 0L
    private var speedWindowStartDistance = 0.0
    private var speedWindowSpeed = 0f
    private var lastTickMs = 0L
    private var accumulatedMs = 0L
    private var ticker: Job? = null
    private var csv: BufferedWriter? = null
    private var csvFile: File? = null
    private var wakeLock: PowerManager.WakeLock? = null

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        when (intent?.action) {
            ACTION_START -> start(withoutFix = false)
            ACTION_START_WITHOUT_FIX -> start(withoutFix = true)
            ACTION_PAUSE -> pause()
            ACTION_RESUME -> resume()
            ACTION_STOP -> stopAndSave()
        }
        return START_STICKY
    }

    @SuppressLint("MissingPermission") // start() 里先检查
    private fun start(withoutFix: Boolean) {
        if (running) return
        PhoneRideHub.clearError()
        if (!granted(Manifest.permission.ACCESS_FINE_LOCATION)) return fail("没有精确定位权限，无法记录")
        val problem = gpsProblem(this)
        if (problem != null) return fail(problem)

        try {
            if (Build.VERSION.SDK_INT >= 29) startForeground(NOTIFICATION_ID, notification(), ServiceInfo.FOREGROUND_SERVICE_TYPE_LOCATION)
            else startForeground(NOTIFICATION_ID, notification())
        } catch (e: Exception) {
            return fail("无法启动前台服务：${e.message}")
        }

        if (!openCsv()) return fail("无法写入手机存储，记录没有开始")
        running = true
        metrics = PhoneRideMetrics()
        PhoneRideHub.updateMetrics(metrics)
        lastPoint = null
        lastLocation = null
        lastFixMs = 0L
        lastFixElapsedMs = 0L
        speedWindowStartMs = SystemClock.elapsedRealtime()
        speedWindowStartDistance = 0.0
        speedWindowSpeed = 0f
        accumulatedMs = 0L
        lastTickMs = SystemClock.elapsedRealtime()

        val started = PhoneRideHub.dispatch(if (withoutFix) PhoneRide.Event.StartWithoutFix else PhoneRide.Event.Start, quiet = true)
        if (!started.active) return fail("已经在骑行")

        getSystemService(LocationManager::class.java)
            .requestLocationUpdates(LocationManager.GPS_PROVIDER, 1_000L, 0f, locationListener, locationThread.looper)

        wakeLock = getSystemService(PowerManager::class.java)
            .newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "openride:phone-ride").apply { acquire() }

        ticker = scope.launch {
            while (isActive && running) {
                delay(1_000)
                tick()
            }
        }
    }

    private fun pause() {
        if (!running) return
        PhoneRideHub.dispatch(PhoneRide.Event.Pause)
        lastPoint = null
        lastLocation = null
        lastFixElapsedMs = 0L
        speedWindowStartMs = SystemClock.elapsedRealtime()
        speedWindowStartDistance = metrics.distanceM
        speedWindowSpeed = 0f
        metrics = metrics.copy(speedMps = 0f)
        PhoneRideHub.updateMetrics(metrics)
        notifyNotification()
    }

    private fun resume() {
        if (!running) return
        PhoneRideHub.dispatch(PhoneRide.Event.Resume)
        lastPoint = null
        lastLocation = null
        lastFixElapsedMs = 0L
        speedWindowStartMs = SystemClock.elapsedRealtime()
        speedWindowStartDistance = metrics.distanceM
        speedWindowSpeed = 0f
        lastTickMs = SystemClock.elapsedRealtime()
    }

    /** 结束即保存（DESIGN「记录与数据」）；CSV 写失败停在 SAVE_FAILED，文件保留 */
    private fun stopAndSave() {
        val state = PhoneRideHub.ride.value.state
        if (state == PhoneRide.State.ACQUIRING) {
            running = false
            stopSources()
            runCatching { csv?.close() }
            csv = null
            PhoneRideHub.dispatch(PhoneRide.Event.Stop)
            finishService()
            return
        }
        if (!running) return
        PhoneRideHub.dispatch(PhoneRide.Event.Stop)
        val job = PhoneRideHub.ride.value.saveJob
        running = false
        stopSources()
        scope.launch(Dispatchers.IO) {
            val ok = runCatching {
                csv?.flush()
                csv?.close()
                csv != null
            }.getOrDefault(false)
            csv = null
            PhoneRideHub.setSavedFile(csvFile?.absolutePath)
            withContext(Dispatchers.Main) {
                PhoneRideHub.dispatch(if (ok) PhoneRide.Event.Saved(job) else PhoneRide.Event.SaveFailed(job), quiet = true)
                finishService()
            }
        }
    }

    private fun tick() {
        if (!running) return
        val now = SystemClock.elapsedRealtime()
        val state = PhoneRideHub.ride.value.state
        if (state == PhoneRide.State.RECORDING) accumulatedMs += now - lastTickMs
        lastTickMs = now
        val sec = (accumulatedMs / 1000).toInt()

        if (state == PhoneRide.State.RECORDING && now - lastFixMs > 10_000L) {
            PhoneRideHub.dispatch(PhoneRide.Event.Gnss(PhoneRide.Gps.NONE), quiet = true)
        }
        val winDt = (now - speedWindowStartMs) / 1000.0
        if (winDt >= 5.0) {
            val moved = metrics.distanceM - speedWindowStartDistance
            val v = (moved / winDt).toFloat()
            // 5 秒窗口，避免定位点忽快忽慢；超过 90 km/h 的跳点不当作真实速度
            speedWindowSpeed = if (v in 0.3f..25f) v else 0f
            speedWindowStartMs = now
            speedWindowStartDistance = metrics.distanceM
        }
        if (now - lastFixMs > 5_000L) speedWindowSpeed = 0f
        val speed = if (state == PhoneRide.State.RECORDING) speedWindowSpeed else 0f
        metrics = metrics.copy(
            elapsedSec = sec,
            movingSec = sec,
            speedMps = speed,
        )
        PhoneRideHub.updateMetrics(metrics)
        notifyNotification()
        runCatching { csv?.flush() }
    }

    private fun onFix(l: Location) {
        if (!running) return
        val now = SystemClock.elapsedRealtime()
        // 模拟器和部分厂商会一次注入/缓存多条密集回调；200 ms 内只收第一条，避免重复计里程
        if (lastFixElapsedMs > 0L && now - lastFixElapsedMs < 200L) return
        lastFixMs = now
        val gps = if (l.hasAccuracy() && l.accuracy > 30f) PhoneRide.Gps.WEAK else PhoneRide.Gps.OK
        PhoneRideHub.dispatch(PhoneRide.Event.Gnss(gps), quiet = true)
        val state = PhoneRideHub.ride.value.state
        if (state != PhoneRide.State.RECORDING) {
            lastLocation = Location(l)
            return
        }

        val dt = if (lastFixElapsedMs > 0L) (now - lastFixElapsedMs).coerceAtLeast(500L) / 1000.0 else 0.0
        lastFixElapsedMs = now
        val moved = lastLocation?.let { l.distanceTo(it).toDouble() } ?: 0.0
        val computed = if (dt > 0.2 && moved > 0.0) (moved / dt).toFloat() else 0f
        val speed = if (l.hasSpeed() && l.speed > 0.3f) l.speed else computed
        val point = RidePoint(l.latitude, l.longitude, speed, l.accuracy.takeIf { l.hasAccuracy() })
        metrics = metrics.withPoint(lastPoint, point)
        lastPoint = point
        // LocationManager 可能复用同一个 Location 对象；存副本，否则 distanceTo 永远是 0
        lastLocation = Location(l)
        PhoneRideHub.updateMetrics(metrics)
        writeCsv(l, point)
    }

    private fun writeCsv(l: Location, p: RidePoint) {
        val out = csv ?: return
        val row = buildString {
            append(System.currentTimeMillis()).append(',')
            append(metrics.elapsedSec).append(',')
            append(String.format(Locale.US, "%.7f", p.lat)).append(',')
            append(String.format(Locale.US, "%.7f", p.lon)).append(',')
            append(String.format(Locale.US, "%.1f", l.altitude.takeIf { l.hasAltitude() } ?: 0f)).append(',')
            append(String.format(Locale.US, "%.2f", p.speedMps ?: 0f)).append(',')
            append(String.format(Locale.US, "%.1f", metrics.distanceM)).append(',')
            append(String.format(Locale.US, "%.1f", p.accuracyM ?: 0f)).append('\n')
        }
        synchronized(this) { runCatching { out.write(row) } }
    }

    private fun openCsv(): Boolean {
        val dir = getExternalFilesDir("rides") ?: filesDir
        if (!dir.exists() && !dir.mkdirs()) return false
        val name = "ride-" + SimpleDateFormat("yyyyMMdd-HHmmss", Locale.US).format(Date()) + ".csv"
        csvFile = File(dir, name)
        return runCatching {
            csv = csvFile!!.bufferedWriter()
            csv!!.write("time_utc_ms,elapsed_s,lat,lon,alt_m,speed_mps,distance_m,accuracy_m\n")
            csv!!.flush()
            true
        }.getOrDefault(false)
    }

    private fun stopSources() {
        ticker?.cancel(); ticker = null
        locationHandler.post {
            getSystemService(LocationManager::class.java).removeUpdates(locationListener)
        }
        wakeLock?.takeIf { it.isHeld }?.release(); wakeLock = null
    }

    private fun finishService() {
        stopForeground(STOP_FOREGROUND_REMOVE)
        stopSelf()
    }

    private fun fail(why: String) {
        running = false
        stopSources()
        runCatching { csv?.close() }
        csv = null
        PhoneRideHub.fail(why)
        finishService()
    }

    override fun onDestroy() {
        if (running) {
            running = false
            stopSources()
            runCatching { csv?.flush(); csv?.close() }
            csv = null
            PhoneRideHub.fail("记录被系统中断，已写入的 CSV 还在手机的 rides 目录")
        }
        scope.cancel()
        locationThread.quitSafely()
        super.onDestroy()
    }

    private fun granted(p: String) = checkSelfPermission(p) == PackageManager.PERMISSION_GRANTED

    // API 29 及以下没有默认实现，必须写完整对象，不能写 lambda
    private val locationListener = object : LocationListener {
        override fun onLocationChanged(l: Location) {
            scope.launch { onFix(l) }
        }
        @Deprecated("API 29 及以下会调")
        override fun onStatusChanged(provider: String?, status: Int, extras: Bundle?) {}
        override fun onProviderEnabled(provider: String) {}
        override fun onProviderDisabled(provider: String) {}
    }

    private fun notification(): Notification {
        val nm = getSystemService(NotificationManager::class.java)
        nm.createNotificationChannel(NotificationChannel(CHANNEL, "手机骑行记录", NotificationManager.IMPORTANCE_LOW))
        return buildNotification(PhoneRideHub.metrics.value, PhoneRideHub.ride.value)
    }

    private fun notifyNotification() {
        if (!running) return
        getSystemService(NotificationManager::class.java)
            .notify(NOTIFICATION_ID, buildNotification(metrics, PhoneRideHub.ride.value))
    }

    private fun buildNotification(m: PhoneRideMetrics, r: PhoneRide): Notification {
        fun action(a: String, label: String, req: Int) = Notification.Action.Builder(
            null, label,
            PendingIntent.getService(this, req, Intent(this, PhoneRideService::class.java).setAction(a), PendingIntent.FLAG_IMMUTABLE),
        ).build()
        val open = PendingIntent.getActivity(this, 0, Intent(this, MainActivity::class.java), PendingIntent.FLAG_IMMUTABLE)
        val paused = r.state == PhoneRide.State.PAUSED
        val km = String.format(Locale.US, "%.2f km", m.distanceKm)
        val time = String.format(Locale.US, "%d:%02d", m.elapsedSec / 60, m.elapsedSec % 60)
        return Notification.Builder(this, CHANNEL)
            .setSmallIcon(android.R.drawable.ic_menu_mylocation)
            .setContentTitle((if (paused) "已暂停 · " else "骑行中 · ") + km)
            .setContentText("$time · 点击返回 OpenRide")
            .setContentIntent(open)
            .setOngoing(true)
            .addAction(action(if (paused) ACTION_RESUME else ACTION_PAUSE, if (paused) "继续" else "暂停", 1))
            .addAction(action(ACTION_STOP, "结束", 2))
            .build()
    }

    companion object {
        const val ACTION_START = "io.github.pathgao.openride.ride.START"
        const val ACTION_START_WITHOUT_FIX = "io.github.pathgao.openride.ride.START_NO_FIX"
        const val ACTION_PAUSE = "io.github.pathgao.openride.ride.PAUSE"
        const val ACTION_RESUME = "io.github.pathgao.openride.ride.RESUME"
        const val ACTION_STOP = "io.github.pathgao.openride.ride.STOP"
        private const val CHANNEL = "phone-ride"
        private const val NOTIFICATION_ID = 2

        /** 开始前检查，界面也用它给出更具体的提示 */
        fun gpsProblem(ctx: Context): String? {
            val lm = ctx.getSystemService(LocationManager::class.java)
            return when {
                LocationManager.GPS_PROVIDER !in lm.allProviders -> "这部手机没有卫星定位，无法记录"
                !lm.isProviderEnabled(LocationManager.GPS_PROVIDER) -> "定位服务已关闭，请在系统设置里打开后再记录"
                else -> null
            }
        }

        /** 只从可见界面启动，避免 startForegroundService 在前置检查失败时把 App 弄崩 */
        fun send(ctx: Context?, action: String) {
            ctx ?: return
            ctx.startService(Intent(ctx, PhoneRideService::class.java).setAction(action))
        }
    }
}
