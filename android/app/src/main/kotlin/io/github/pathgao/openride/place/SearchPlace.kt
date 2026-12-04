package io.github.pathgao.openride.place

/** 搜索结果。坐标一律 WGS-84（高德返回 GCJ-02，入库前转换） */
data class SearchPlace(val name: String, val detail: String, val lat: Double, val lon: Double)
