# 回放文件格式

草案，2026-11-30。手机录的骑行数据文件（`.orrec.zip`）的唯一定义。安卓 App 写它（ANDROID 第 13 节），固件的 PC 模拟器和 `core/` 单测读它回放（FIRMWARE §5.6、§16）。两端都只依赖本文，改格式要在同一个提交里改本文和两端代码。

2026-11-30 定：从 ANDROID 13.2 搬出来单独成文，和 PROTOCOL 同级（原 ANDROID U15）。

## 1. 文件

一个 zip，文件名 `ride-YYYYMMDD-HHMMSS.orrec.zip`：

```
meta.json        {"format":"openride-recording","version":1,"device":"<机型>","android":<API>,
                  "start_utc_ms":…, "start_elapsed_ns":…,     // 一对锚点，把单调时钟换成 UTC
                  "sensors":[{"type":"gyro","name":…,"vendor":…,"resolution":…,"max_range":…}],
                  "ble":[{"addr_hash":…,"service":"180d","char":"2a37","name":…}],
                  "mount":"handlebar|pocket|unknown"}
location.csv     t_ns,lat,lon,alt_m,h_acc_m,v_acc_m,speed_mps,bearing_deg,bearing_valid
nmea.txt         t_ns<TAB>原始句子
imu.csv          t_ns,kind,x,y,z            kind = acc|gyro|mag|acc_u|gyro_u|mag_u，单位 m/s²、rad/s、µT
baro.csv         t_ns,hpa
ble.csv          t_ns,service,char,hex       原始通知字节，不解析
events.csv       t_ns,event                  开始、暂停、用户打的标记（「进隧道」「出隧道」）
```

## 2. 约定

- 格式带版本号：`meta.json` 的 `format` 和 `version`。
- `t_ns` 一律是 `SystemClock.elapsedRealtimeNanos()` 时基（传感器事件的 `timestamp` 在多数设备上是这个时基，个别设备不是，导出时按 meta 里的锚点检查跨度是否一致，ANDROID A19）。
- 坐标 WGS-84（AGENTS.md）。不做 GCJ 转换。
- BLE 地址做哈希，不存原值。
- 单元格取值（2026-12-01 加）：没有的数值留空，不写 0；`bearing_valid` 写 `true` 或 `false`；`ble.csv` 的 `service`、`char` 是 4 位十六进制的 16 位 UUID（如 `180d`），128 位 UUID 的通知不录；`hex` 是不带分隔的十六进制字节。读取器把不合这些约定的行当坏行跳过并计数。
- 回放端只依赖这个格式，不依赖手机。
- 固件侧的读取器是 `firmware/core/recording`：解析 `meta.json` 锚点和各文件的行，按 `t_ns` 合并。zip 由调用方（PC 工具）先解开，`core/` 不带解压代码。
