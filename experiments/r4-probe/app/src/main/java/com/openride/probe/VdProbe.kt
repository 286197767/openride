package com.openride.probe

import android.app.Presentation
import android.content.Context
import android.graphics.Bitmap
import android.graphics.PixelFormat
import android.hardware.display.DisplayManager
import android.hardware.display.VirtualDisplay
import android.media.Image
import android.media.ImageReader
import android.os.Handler
import android.os.HandlerThread
import android.os.Looper
import android.view.WindowManager
import com.amap.api.maps.AMap
import com.amap.api.maps.TextureMapView

// 高德地图画在服务自己建的私有 VirtualDisplay 上，帧从 ImageReader 取，不依赖 Activity
class VdProbe(private val ctx: Context, private val event: (String) -> Unit) {
    private val size = 480
    private val reader = ImageReader.newInstance(size, size, PixelFormat.RGBA_8888, 3)
    private val readerThread = HandlerThread("vd-reader").apply { start() }
    private val rh = Handler(readerThread.looper)
    private val main = Handler(Looper.getMainLooper())
    private var held: Image? = null      // 只在 rh 线程读写
    private var frames = 0               // 只在 rh 线程读写；每次 grab 清零
    private var vd: VirtualDisplay? = null
    private var presentation: Presentation? = null
    private var mapView: TextureMapView? = null
    var map: AMap? = null; private set
    var error: String? = null; private set

    fun start() {
        reader.setOnImageAvailableListener({ r ->
            val img = r.acquireLatestImage() ?: return@setOnImageAvailableListener
            held?.close(); held = img; frames++
        }, rh)
        try {
            val dm = ctx.getSystemService(DisplayManager::class.java)
            val cb = object : VirtualDisplay.Callback() {
                override fun onPaused() = event("vd-paused")
                override fun onResumed() = event("vd-resumed")
                override fun onStopped() = event("vd-stopped")
            }
            val d = dm.createVirtualDisplay("r4-vd", size, size, 240, reader.surface,
                DisplayManager.VIRTUAL_DISPLAY_FLAG_OWN_CONTENT_ONLY, cb, main)
            vd = d
            event("vd-created:displayId=${d.display.displayId}:state=${d.display.state}")
            val p = Presentation(ctx, d.display)
            p.window?.setFlags(WindowManager.LayoutParams.FLAG_HARDWARE_ACCELERATED,
                WindowManager.LayoutParams.FLAG_HARDWARE_ACCELERATED)
            val mv = TextureMapView(p.context).also { it.onCreate(null) }
            p.setContentView(mv)
            p.show()
            mv.onResume()
            presentation = p; mapView = mv; map = mv.map
            event("vd-presentation-shown")
        } catch (e: Throwable) {
            error = "${e.javaClass.simpleName}: ${e.message}".replace(',', ';').replace('\n', ' ')
            event("vd-error:$error")
        }
    }

    /** 主线程回调：最近一帧（可能是旧帧）和自上次 grab 以来新到的帧数 */
    fun grab(cb: (Bitmap?, Int, String) -> Unit) = rh.post {
        val n = frames; frames = 0
        val bmp = held?.toBitmap()
        val state = vd?.display?.state ?: -1
        main.post { cb(bmp, n, "displayState=$state") }
    }

    fun stop() {
        mapView?.onDestroy(); presentation?.dismiss(); vd?.release()
        rh.post { held?.close(); held = null; reader.close(); readerThread.quitSafely() }
    }
}

private fun Image.toBitmap(): Bitmap {
    val plane = planes[0]
    val buf = plane.buffer.apply { rewind() }
    val w = plane.rowStride / plane.pixelStride
    val full = Bitmap.createBitmap(w, height, Bitmap.Config.ARGB_8888).apply { copyPixelsFromBuffer(buf) }
    return if (w == width) full else Bitmap.createBitmap(full, 0, 0, width, height)
}
