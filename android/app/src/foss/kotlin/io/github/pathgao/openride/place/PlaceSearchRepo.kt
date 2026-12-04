package io.github.pathgao.openride.place

import android.content.Context
import java.io.IOException

/** `foss` 变体不带高德，地点搜索不可用；界面会显示这句话 */
object PlaceSearchRepo {
    suspend fun search(context: Context, query: String): List<SearchPlace> =
        throw IOException("高德地点搜索只在 full 包；foss 包没有地图数据源")
}
