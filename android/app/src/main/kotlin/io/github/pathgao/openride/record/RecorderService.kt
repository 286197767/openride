package io.github.pathgao.openride.record

import android.Manifest
import android.annotation.SuppressLint
import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.bluetooth.BluetoothManager
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.content.pm.ServiceInfo
import android.hardware.Sensor
import android.hardware.SensorEvent
import android.hardware.SensorEventListener
import android.hardware.SensorManager
import android.location.LocationListener
import android.location.LocationManager
import android.location.OnNmeaMessageListener
import android.os.Build
import android.os.Handler
import android.os.HandlerThread
import android.os.IBinder
import android.os.PowerManager
import android.os.SystemClock
import io.github.pathgao.openride.MainActivity
import io.github.pathgao.openride.core.recording.BleInfo
import io.github.pathgao.openride.core.recording.Events
import io.github.pathgao.openride.core.recording.ImuKind
import io.github.pathgao.openride.core.recording.Meta
import io.github.pathgao.openride.core.recording.Recording
import io.github.pathgao.openride.core.recording.RecordingWriter
import io.github.pathgao.openride.core.recording.SensorInfo
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import kotlinx.coroutines.delay
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch
import java.io.File
import java.security.SecureRandom
import java.time.LocalDateTime
import java.util.Collections
import java.util.concurrent.atomic.AtomicLong

/**
 * 手机录骑行数据（ANDROID 第 13 节），写 RECORDING.md 定义的 .orrec.zip。
 * 状态只在主线程改，[Recorder.state] 是它的投影。传感器回调在 [sensorThread]，只写文件和计数。
 */
class RecorderService : Service() {
    private class Session(
        val writer: RecordingWriter,
        val parts: File,
        val zip: File,
        val meta: Meta,
        val salt: ByteArray,
    )

    @Volatile private var session: Session? = null
    private val sensorThread = HandlerThread("rec-sensors").apply { start() }
    private val sensorHandler = Handler(sensorThread.looper)
    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.Main)
    private val counts = List(6) { AtomicLong() }
    private val bleInfo = Collections.synchronizedList(ArrayList<BleInfo>())
    private val bleSensors = ArrayList<BleSensorRecorder>()
    private var wakeLock: PowerManager.WakeLock? = null

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        when (intent?.action) {
            ACTION_START -> if (Recorder.state.value is RecState.Idle) {
                start(intent.getStringExtra(EXTRA_MOUNT) ?: "unknown", intent.getStringArrayListExtra(EXTRA_SENSORS).orEmpty())
            }
            ACTION_MARK -> mark()
            ACTION_STOP -> stop()
        }
        if (session == null && Recorder.state.value !is RecState.Exporting) stopSelf()
        return START_NOT_STICKY
    }

    @SuppressLint("MissingPermission")  // 定位权限在 start 前检查过
    private fun start(mount: String, sensorAddresses: List<String>) {
        val problem = if (!granted(Manifest.permission.ACCESS_FINE_LOCATION)) "没有精确定位权限，无法录制" else gpsProblem(this)
        if (problem != null) {
            Recorder.mutable.value = RecState.Idle(error = problem)
            return
        }
        val bleAllowed = sensorAddresses.isNotEmpty() && (Build.VERSION.SDK_INT < 31 || granted(Manifest.permission.BLUETOOTH_CONNECT))
        // Android 14 起 connectedDevice 类型要先有蓝牙权限，否则 startForeground 抛异常
        var type = ServiceInfo.FOREGROUND_SERVICE_TYPE_LOCATION
        if (bleAllowed) type = type or ServiceInfo.FOREGROUND_SERVICE_TYPE_CONNECTED_DEVICE
        try {
            if (Build.VERSION.SDK_INT >= 29) startForeground(NOTIFICATION_ID, notification(), type) else startForeground(NOTIFICATION_ID, notification())
        } catch (e: Exception) {
            Recorder.mutable.value = RecState.Idle(error = "无法启动前台服务：${e.message}")
            return
        }

        val now = LocalDateTime.now()
        val startUtc = System.currentTimeMillis()
        val startNs = SystemClock.elapsedRealtimeNanos()
        val parts = File(getExternalFilesDir("recording-parts"), "$startNs")
        val writer = RecordingWriter(parts)
        val sm = getSystemService(SensorManager::class.java)
        val sensors = IMU.mapNotNull { (type, kind) -> sm.getDefaultSensor(type)?.let { it to kind } }
        val baro = sm.getDefaultSensor(Sensor.TYPE_PRESSURE)
        val meta = Meta(
            device = "${Build.MANUFACTURER} ${Build.MODEL}", android = Build.VERSION.SDK_INT,
            start_utc_ms = startUtc, start_elapsed_ns = startNs,
            sensors = sensors.map { (s, k) -> s.info(k.csv) } + listOfNotNull(baro?.info("baro")),
            mount = mount,
        )
        val s = Session(writer, parts, File(getExternalFilesDir("recordings"), RecordingWriter.fileName(now)), meta,
            ByteArray(16).also(SecureRandom()::nextBytes))
        session = s
        counts.forEach { it.set(0) }; bleInfo.clear()
        writer.event(startNs, Events.START)

        sensors.forEach { (sensor, kind) ->
            sm.registerListener(listener { e -> writer.imu(e.timestamp, kind, e.values[0], e.values[1], e.values[2]); counts[2].incrementAndGet() },
                sensor, 10_000, sensorHandler)
        }
        baro?.let { sm.registerListener(listener { e -> writer.baro(e.timestamp, e.values[0]); counts[3].incrementAndGet() }, it, SensorManager.SENSOR_DELAY_FASTEST, sensorHandler) }

        val lm = getSystemService(LocationManager::class.java)
        lm.requestLocationUpdates(LocationManager.GPS_PROVIDER, 1_000L, 0f, locationListener, sensorThread.looper)
        lm.addNmeaListener(nmeaListener, sensorHandler)

        if (bleAllowed) {
            val bt = getSystemService(BluetoothManager::class.java).adapter
            sensorAddresses.forEach { addr ->
                val dev = bt.getRemoteDevice(addr)
                val name = runCatching { dev.name }.getOrNull().orEmpty()
                bleSensors += BleSensorRecorder(this, dev, scope,
                    onFound = { svc, chr -> bleInfo += BleInfo(RecordingWriter.addrHash(addr, s.salt), svc, chr, name) },
                    // 几个传感器的通知在不同的 Binder 线程上到达：取时刻和写入放在同一把锁里，ble.csv 才按 t_ns 有序（RECORDING.md 第 3 节）
                    onValue = { svc, chr, v ->
                        synchronized(writer) { writer.ble(SystemClock.elapsedRealtimeNanos(), svc, chr, v) }
                        counts[4].incrementAndGet()
                    },
                ).also { it.start() }
            }
        }

        wakeLock = getSystemService(PowerManager::class.java).newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "openride:record").apply { acquire() }
        Recorder.mutable.value = RecState.Recording(startNs, Counts())
        scope.launch {
            while (isActive && session === s) {
                Recorder.mutable.value = RecState.Recording(startNs, snapshot())
                delay(1_000)
            }
        }
    }

    private fun mark() {
        val s = session ?: return
        s.writer.event(SystemClock.elapsedRealtimeNanos(), Events.MARK)
        counts[5].incrementAndGet()
        Recorder.mutable.value = (Recorder.state.value as? RecState.Recording)?.copy(counts = snapshot()) ?: return
    }

    private fun stop() {
        val s = session ?: return
        session = null
        stopSources()
        s.writer.event(SystemClock.elapsedRealtimeNanos(), Events.STOP)
        Recorder.mutable.value = RecState.Exporting
        val meta = s.meta.copy(ble = bleInfo.toList())
        scope.launch(Dispatchers.IO) {
            val result = runCatching {
                s.writer.finish(meta, s.zip)
                s.parts.deleteRecursively()
                // 读回失败也已导出，按时基检查没通过报
                Export(s.zip, runCatching { Recording.read(s.zip).timebaseProblems() }.getOrElse { listOf("读回失败：${it.message}") })
            }
            Recorder.mutable.value = result.fold({ RecState.Idle(last = it) }, { RecState.Idle(error = "导出失败：${it.message}") })
            launch(Dispatchers.Main) { stopForeground(STOP_FOREGROUND_REMOVE); stopSelf() }
        }
    }

    private fun stopSources() {
        val sm = getSystemService(SensorManager::class.java)
        listeners.forEach(sm::unregisterListener); listeners.clear()
        // 不在主线程退订定位：模拟器上 system_server 退订 NMEA 时和 GNSS HAL 互相等锁卡死过，主线程跟着卡就是 ANR，
        // 导出也停在那里。回调在 session 置空后什么都不写，退订晚一点无妨
        sensorHandler.post { getSystemService(LocationManager::class.java).run { removeUpdates(locationListener); removeNmeaListener(nmeaListener) } }
        bleSensors.forEach { it.stop() }; bleSensors.clear()
        wakeLock?.takeIf { it.isHeld }?.release(); wakeLock = null
    }

    override fun onDestroy() {
        // 系统停掉服务时还在录：停采集、关文件，已写的部分留在 recording-parts 下
        session?.let { stopSources(); it.writer.close(); Recorder.mutable.value = RecState.Idle(error = "录制被系统中断，未导出的数据在 ${it.parts}") }
        session = null
        scope.cancel()
        sensorThread.quitSafely()
        super.onDestroy()
    }

    private val listeners = ArrayList<SensorEventListener>()

    private fun listener(f: (SensorEvent) -> Unit) = object : SensorEventListener {
        override fun onSensorChanged(e: SensorEvent) = f(e)
        override fun onAccuracyChanged(s: Sensor?, accuracy: Int) {}
    }.also { listeners += it }

    private val locationListener = LocationListener { l ->
        val w = session?.writer ?: return@LocationListener
        w.location(l.elapsedRealtimeNanos, l.latitude, l.longitude,
            l.altitude.takeIf { l.hasAltitude() }, l.accuracy.takeIf { l.hasAccuracy() },
            l.verticalAccuracyMeters.takeIf { l.hasVerticalAccuracy() }, l.speed.takeIf { l.hasSpeed() },
            l.bearing.takeIf { l.hasBearing() })
        counts[0].incrementAndGet()
    }

    // NMEA 回调给的时间戳不是 elapsedRealtime 时基，按收到的时刻记
    private val nmeaListener = OnNmeaMessageListener { msg, _ ->
        session?.writer?.nmea(SystemClock.elapsedRealtimeNanos(), msg) ?: return@OnNmeaMessageListener
        counts[1].incrementAndGet()
    }

    private fun snapshot() = Counts(counts[0].get(), counts[1].get(), counts[2].get(), counts[3].get(), counts[4].get(), counts[5].get())

    private fun granted(p: String) = checkSelfPermission(p) == PackageManager.PERMISSION_GRANTED

    private fun Sensor.info(type: String) = SensorInfo(type, name, vendor, resolution, maximumRange)

    private fun notification(): Notification {
        val nm = getSystemService(NotificationManager::class.java)
        nm.createNotificationChannel(NotificationChannel(CHANNEL, "录骑行数据", NotificationManager.IMPORTANCE_LOW))
        fun action(a: String, req: Int) = PendingIntent.getService(this, req, Intent(this, RecorderService::class.java).setAction(a), PendingIntent.FLAG_IMMUTABLE)
        val open = PendingIntent.getActivity(this, 0, Intent(this, MainActivity::class.java), PendingIntent.FLAG_IMMUTABLE)
        return Notification.Builder(this, CHANNEL)
            .setSmallIcon(android.R.drawable.ic_menu_mylocation)
            .setContentTitle("正在录骑行数据")
            .setContentText("点「标记」打标记；打开本 App 时也可按音量键")
            .setContentIntent(open).setOngoing(true)
            .addAction(Notification.Action.Builder(null, "标记", action(ACTION_MARK, 1)).build())
            .addAction(Notification.Action.Builder(null, "停止并导出", action(ACTION_STOP, 2)).build())
            .build()
    }

    companion object {
        const val ACTION_START = "io.github.pathgao.openride.record.START"
        const val ACTION_MARK = "io.github.pathgao.openride.record.MARK"
        const val ACTION_STOP = "io.github.pathgao.openride.record.STOP"
        const val EXTRA_MOUNT = "mount"
        const val EXTRA_SENSORS = "sensors"
        private const val CHANNEL = "recording"
        private const val NOTIFICATION_ID = 1

        /** 100 Hz（10 000 µs），未校准版另录（13.1） */
        private val IMU = listOf(
            Sensor.TYPE_ACCELEROMETER to ImuKind.ACC, Sensor.TYPE_GYROSCOPE to ImuKind.GYRO, Sensor.TYPE_MAGNETIC_FIELD to ImuKind.MAG,
            Sensor.TYPE_ACCELEROMETER_UNCALIBRATED to ImuKind.ACC_U, Sensor.TYPE_GYROSCOPE_UNCALIBRATED to ImuKind.GYRO_U,
            Sensor.TYPE_MAGNETIC_FIELD_UNCALIBRATED to ImuKind.MAG_U,
        )

        /** 录制页在申请前台服务前先查，服务里再查一次：没有 GPS 时 requestLocationUpdates 会抛异常，关着时录不到定位 */
        fun gpsProblem(ctx: Context): String? {
            val lm = ctx.getSystemService(LocationManager::class.java)
            return when {
                LocationManager.GPS_PROVIDER !in lm.allProviders -> "这部手机没有卫星定位，无法录制"
                !lm.isProviderEnabled(LocationManager.GPS_PROVIDER) -> "定位服务已关闭，请在系统设置里打开后再录制"
                else -> null
            }
        }

        fun send(ctx: Context, action: String, f: Intent.() -> Unit = {}) {
            val i = Intent(ctx, RecorderService::class.java).setAction(action).apply(f)
            if (action == ACTION_START) ctx.startForegroundService(i) else ctx.startService(i)
        }
    }
}
