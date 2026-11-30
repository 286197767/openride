import org.jetbrains.kotlin.gradle.dsl.JvmTarget

// OSM PBF → .orm 转换器（MAPFORMAT §10），M6 实现。App 和命令行共用（ANDROID K10）。
plugins {
    alias(libs.plugins.kotlin.jvm)
    application
}

java { sourceCompatibility = JavaVersion.VERSION_17; targetCompatibility = JavaVersion.VERSION_17 }
kotlin { compilerOptions { jvmTarget.set(JvmTarget.JVM_17) } }
application { mainClass.set("io.github.pathgao.openride.mapconv.MainKt") }

dependencies {
    testImplementation(libs.junit)
}
