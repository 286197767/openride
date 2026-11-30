package com.openride.probe

import android.Manifest
import android.app.Activity
import android.content.Intent
import android.os.Build
import android.os.Bundle
import android.widget.Button
import android.widget.LinearLayout
import android.widget.TextView
import com.amap.api.maps.MapsInitializer
import com.amap.api.maps.TextureMapView

class MainActivity : Activity() {
    private lateinit var mapView: TextureMapView

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        // 高德 8.1 起要求先声明隐私合规，否则地图不初始化
        MapsInitializer.updatePrivacyShow(this, true, true)
        MapsInitializer.updatePrivacyAgree(this, true)

        mapView = TextureMapView(this).also { it.onCreate(savedInstanceState) }
        Probe.map = mapView.map

        val status = TextView(this).apply { text = "日志：Android/data/com.openride.probe/files/shots/log.csv" }
        val start = Button(this).apply {
            text = "开始"
            setOnClickListener { startForegroundService(Intent(this@MainActivity, ProbeService::class.java)) }
        }
        val stop = Button(this).apply {
            text = "停止"
            setOnClickListener { stopService(Intent(this@MainActivity, ProbeService::class.java)) }
        }
        setContentView(LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            addView(start); addView(stop); addView(status)
            addView(mapView, LinearLayout.LayoutParams(-1, -1))
        })

        if (Build.VERSION.SDK_INT >= 33) requestPermissions(arrayOf(Manifest.permission.POST_NOTIFICATIONS), 0)
    }

    override fun onResume() { super.onResume(); mapView.onResume() }

    // 故意不调用 mapView.onPause()：要测的就是锁屏后地图还能不能继续渲染
    override fun onPause() { super.onPause() }

    override fun onDestroy() {
        Probe.map = null
        mapView.onDestroy()
        super.onDestroy()
    }
}
