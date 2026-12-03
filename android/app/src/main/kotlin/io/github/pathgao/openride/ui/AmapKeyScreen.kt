package io.github.pathgao.openride.ui

import android.content.Context
import android.content.pm.PackageManager
import android.os.Build
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.text.selection.SelectionContainer
import androidx.compose.material3.Checkbox
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalUriHandler
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.text.input.VisualTransformation
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import io.github.pathgao.openride.core.settings.AmapKey
import io.github.pathgao.openride.settings.AmapKeyStore
import io.github.pathgao.openride.settings.AmapRuntimes
import io.github.pathgao.openride.ui.components.ActionButton
import io.github.pathgao.openride.ui.components.Note
import io.github.pathgao.openride.ui.components.SectionCard
import io.github.pathgao.openride.ui.components.StatusBadge
import io.github.pathgao.openride.ui.components.Tone
import java.security.MessageDigest

/**
 * 高德 Key（ANDROID 6.6 U13）：让用户把自己的 Key 填在 App 里，不内置、不进仓库。
 *
 * Key 用 Android Keystore 加密后存本机；保存时同时调用隐私合规和 `setApiKey`。高德要求 Key 在一切导航/地图
 * 接口之前设置，所以如果进程里已经初始化过 SDK，界面会提示重启 App。
 */
@Composable
fun AmapKeyScreen(nav: Nav) {
    val keys by AmapKeyStore.keys.collectAsStateWithLifecycle()
    val context = LocalContext.current
    val uri = LocalUriHandler.current

    var sdk by remember { mutableStateOf(keys.sdk) }
    var web by remember { mutableStateOf(keys.web) }
    var reveal by remember { mutableStateOf(false) }
    var consent by remember { mutableStateOf(keys.consented) }
    var message by remember { mutableStateOf<String?>(null) }

    val sdkError = when {
        sdk.isBlank() -> null
        !AmapKey.isWellFormed(sdk) -> "应为 32 位十六进制，当前 ${AmapKey.normalize(sdk).length} 位"
        else -> null
    }
    val webError = when {
        web.isBlank() -> null
        !AmapKey.isWellFormed(web) -> "应为 32 位十六进制，当前 ${AmapKey.normalize(web).length} 位"
        else -> null
    }
    val signing = remember { signingInfo(context) }
    val transformation = if (reveal) VisualTransformation.None else PasswordVisualTransformation()

    SubPage("高德 Key", nav::back) {
        SectionCard("当前状态") {
            Row(Modifier.fillMaxWidth().padding(vertical = 8.dp), verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                StatusBadge(
                    when {
                        !keys.configured -> "未填写"
                        !keys.consented -> "未同意隐私政策"
                        else -> "已配置"
                    },
                    when {
                        !keys.configured -> Tone.WARN
                        !keys.consented -> Tone.WARN
                        else -> Tone.OK
                    },
                )
                if (keys.configured) Text(keys.sdkMasked, fontSize = 13.sp, color = or.ink2)
            }
            when {
                keys.sdkFromBuild -> Note("当前 Key 来自构建配置（local.properties）。在下面保存后会改为只存本机，构建配置仍作为回退", icon = OrIcons.Key)
                keys.configured -> Note("Key 已加密保存在本机，不会写进日志，也不会随备份离开设备", icon = OrIcons.Lock)
                else -> Note("高德算路和底图要用你自己的 Key；没有 Key 时路线页仍可用 OSM 离线地图", icon = OrIcons.Info)
            }
        }

        SectionCard("填写 Key") {
            OutlinedTextField(
                sdk, { sdk = it.trim(); message = null },
                Modifier.fillMaxWidth().padding(top = 10.dp),
                label = { Text("Android 平台 SDK Key") },
                singleLine = true,
                isError = sdkError != null,
                supportingText = { Text(sdkError ?: "32 位十六进制，在高德控制台的 Key 详情里复制") },
                visualTransformation = transformation,
                trailingIcon = { TextButton(onClick = { reveal = !reveal }) { Text(if (reveal) "隐藏" else "显示") } },
            )
            OutlinedTextField(
                web, { web = it.trim(); message = null },
                Modifier.fillMaxWidth().padding(top = 4.dp),
                label = { Text("Web 服务 Key（可选）") },
                singleLine = true,
                isError = webError != null,
                supportingText = { Text(webError ?: "只用于高德静态地图降级；不填不影响导航") },
                visualTransformation = transformation,
            )
            Row(Modifier.fillMaxWidth().padding(top = 8.dp), verticalAlignment = Alignment.CenterVertically) {
                Checkbox(consent, { consent = it; message = null })
                Text("我已阅读并同意《高德地图开放平台隐私权政策》", fontSize = 13.sp, color = or.ink)
            }
            TextButton(onClick = { uri.openUri(PRIVACY_URL) }) { Text("打开高德隐私权政策") }

            ActionButton(
                "保存",
                {
                    val key = AmapKey.normalize(sdk)
                    AmapKeyStore.save(key, web, consent)
                    val applied = AmapRuntimes.install(context, key, consent)
                    message = when {
                        !consent -> "已保存，但未同意隐私政策，高德 SDK 不会启动"
                        applied -> "已保存并交给高德 SDK。若刚才已经用过导航或地图，请重启 App 让新 Key 生效"
                        else -> "已保存。当前进程没能初始化高德 SDK，重启 App 后再试"
                    }
                },
                Modifier.fillMaxWidth().padding(top = 4.dp),
                icon = OrIcons.Check,
                large = true,
            )
            message?.let { Note(it, icon = OrIcons.Info) }
            if (keys.configured) {
                TextButton(onClick = {
                    AmapKeyStore.clear()
                    sdk = ""
                    web = ""
                    consent = false
                    message = "已清除本机保存的 Key，重启 App 后生效"
                }) { Text("清除本机保存的 Key", color = or.err) }
            }
        }

        SectionCard("怎么申请") {
            Note("1. 在 lbs.amap.com 注册，控制台创建应用。\n" +
                "2. 添加 Key，服务选「Android 平台 SDK」，填下面的包名和 SHA1。\n" +
                "3. 需要静态地图降级时，再添加一个「Web 服务」Key 填到上面。", icon = OrIcons.Key)
            TextButton(onClick = { uri.openUri(CONSOLE_URL) }) { Text("打开高德控制台") }
            Note("Key 绑定包名和签名，一个 Key 只能用于一个应用。没有商用授权时只能个人、非商业使用", icon = OrIcons.Info)
        }

        SectionCard("本机签名（申请 Key 时填）") {
            SelectionContainer {
                Text(signing, fontSize = 13.sp, color = or.ink, modifier = Modifier.padding(vertical = 8.dp))
            }
            Note("调试版和发布版的 SHA1 不同，换签名后要重新申请 Key", icon = OrIcons.Info)
        }
    }
}

/** 包名 + 当前签名的 SHA1，直接照抄到高德控制台 */
@Suppress("DEPRECATION")
private fun signingInfo(context: Context): String {
    val pm = context.packageManager
    val pkg = context.packageName
    val flags = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.P) PackageManager.GET_SIGNING_CERTIFICATES else PackageManager.GET_SIGNATURES
    @Suppress("DEPRECATION")
    val info = pm.getPackageInfo(pkg, flags)
    val cert = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.P) {
        info.signingInfo?.apkContentsSigners?.firstOrNull()
    } else {
        @Suppress("DEPRECATION")
        info.signatures?.firstOrNull()
    }
    val sha1 = cert?.toByteArray()?.let { MessageDigest.getInstance("SHA-1").digest(it) }
        ?.joinToString(":") { "%02X".format(it) }
    return "$pkg\nSHA1 $sha1"
}

private const val CONSOLE_URL = "https://lbs.amap.com/dev/"
private const val PRIVACY_URL = "https://lbs.amap.com/pages/privacy/"
