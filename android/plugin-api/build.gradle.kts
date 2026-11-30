// 第三方插件的 AIDL 接口，单独发 AAR（ANDROID K1、第 11 节）。接口在 M7 定。
plugins {
    alias(libs.plugins.android.library)
}

android {
    namespace = "io.github.pathgao.openride.plugin"
    compileSdk = 35
    defaultConfig { minSdk = 26 }
    buildFeatures { aidl = true }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
}
