package io.github.pathgao.openride.place

import android.content.Context
import com.amap.api.services.core.PoiItem
import com.amap.api.services.poisearch.PoiResult
import com.amap.api.services.poisearch.PoiSearch
import io.github.pathgao.openride.core.geo.Gcj02
import io.github.pathgao.openride.settings.AmapKeyStore
import kotlinx.coroutines.suspendCancellableCoroutine
import java.io.IOException
import kotlin.coroutines.resume
import kotlin.coroutines.resumeWithException

/**
 * 高德 POI 搜索（full 变体）。搜索 SDK 随导航合包一起进来，不需要额外依赖。
 * 返回的坐标是 GCJ-02，这里转成 WGS-84 再交给路线/存储（AGENTS）。
 */
object PlaceSearchRepo {
    suspend fun search(context: Context, query: String): List<SearchPlace> {
        val keys = AmapKeyStore.keys.value
        if (!keys.usable) throw IOException("先在「设置 › 高德 Key」里填 Android 平台 SDK Key")
        return suspendCancellableCoroutine { cont ->
            val q = PoiSearch.Query(query.trim(), "", "").apply {
                pageSize = 10
                pageNum = 1
                cityLimit = false
            }
            val search = PoiSearch(context.applicationContext, q)
            search.setOnPoiSearchListener(object : PoiSearch.OnPoiSearchListener {
                override fun onPoiSearched(result: PoiResult?, code: Int) {
                    if (code != 1000 || result == null) {
                        if (cont.isActive) cont.resumeWithException(IOException("高德搜索失败（$code）：Key 需为 Android 平台 SDK Key，且包名/SHA1 要匹配"))
                        return
                    }
                    val list = result.pois.orEmpty().mapNotNull { poi ->
                        val p = poi.latLonPoint ?: return@mapNotNull null
                        val (lat, lon) = Gcj02.gcj02ToWgs84(p.latitude, p.longitude)
                        SearchPlace(poi.title.orEmpty(), poi.snippet.orEmpty(), lat, lon)
                    }
                    if (cont.isActive) cont.resume(list)
                }

                override fun onPoiItemSearched(item: PoiItem?, code: Int) = Unit
            })
            search.searchPOIAsyn()
            cont.invokeOnCancellation { search.setOnPoiSearchListener(null) }
        }
    }
}
