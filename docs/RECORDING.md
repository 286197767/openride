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
- 单元格取值（2026-12-01 加）：没有的数值留空，不写 0。读取器把不合第 3 节细则的行当坏行跳过并计数。
- 回放端只依赖这个格式，不依赖手机。
- 固件侧的读取器是 `firmware/core/recording`：解析 `meta.json` 锚点和各文件的行，按 `t_ns` 合并。zip 由调用方（PC 工具）先解开，`core/` 不带解压代码。

## 3. 细则

2026-12-01 随 App 的第一版实现补齐（`android/core/.../recording/Recording.kt` 是唯一实现，读写共用）：

- zip 里的顺序：`meta.json`、`location.csv`、`nmea.txt`、`imu.csv`、`baro.csv`、`ble.csv`、`events.csv`，每个都在，没数据的只有表头（`nmea.txt` 没有表头）。
- 每个文件的行按 `t_ns` 非递减排列，读取方按此归并多个文件。几路惯性传感器的回调交错到达，App 每路先写一个临时文件，导出时按 `t_ns` 归并成 `imu.csv`。
- CSV 用逗号分隔，不加引号，第一行是表头。缺失的值留空（如没有垂直精度的定位）。浮点数是十进制，可能带指数（如 `1.5E-4`），C 的 `strtod` 能解析。
- `location.csv`：`t_ns` 取 `Location.getElapsedRealtimeNanos()`。`bearing_valid` 为 `1` 或 `0`，为 `0` 时 `bearing_deg` 留空。读取方也接受 `true`、`false`。
- `nmea.txt`：`OnNmeaMessageListener` 给的时间戳不是 `elapsedRealtime` 时基，`t_ns` 取收到回调时的 `elapsedRealtimeNanos()`。句子去掉结尾的回车换行。
- `imu.csv`：`t_ns` 取 `SensorEvent.timestamp`。`_u` 只录未校准值（`values[0..2]`），不录偏置估计。
- `meta.json` 的 `sensors[].type` 取 `acc`、`gyro`、`mag`、`acc_u`、`gyro_u`、`mag_u`、`baro`，只列手机上有的。
- `ble.csv`：`t_ns` 取收到通知时的 `elapsedRealtimeNanos()`；SIG 的 16 位 UUID 写 4 位小写十六进制（`180d`），其他写完整 UUID，固件读取器只认 16 位，128 位的行跳过并计入坏行；`hex` 是小写十六进制，不带分隔符。
- `addr_hash`：SHA-256（每次录制随机生成的 16 字节盐 + 大写的 `AA:BB:CC:DD:EE:FF`）的前 8 字节，16 位小写十六进制。盐不写进文件，所以同一文件内同一传感器的哈希相同，跨文件无法关联，也无法反推地址。
- `events.csv` 的 `event` 取 `start`（`t_ns` 等于 `meta.start_elapsed_ns`）、`mark`（用户打标记）、`stop`。v1 的 App 没有暂停，也不能给标记写文字；要区分「进隧道」「出隧道」按标记的先后。
- 时基检查：每个文件的 `t_ns` 都应落在 `start` 到 `stop` 之间（各放宽 2 s），且不倒退。App 导出后跑一遍，结果显示在录制页（A19）。
- 雷达（2026-12-01 加）：Garmin Varia 的 V1 数据流是 128 位 UUID（服务 `6a4e3200-…`，特征 `6a4e3203-…`，research/radar.md），App 照录完整 UUID。固件读取器认 16 位和 `6a4eXXXX-667b-11e3-949a-0800200c9a66` 这一族（服务和特征必须同族），别的 128 位行仍跳过并计入坏行。ANT+ 传感器手机收不到，不在录制范围内。
- 中断后导出（2026-12-01 加）：录制被中断（进程被杀、关机、存储写满）时，录制目录里已写的部分在下次打开 App 时导出成同样格式的文件。每个文件末尾没写完的半行丢掉；没有 `stop` 事件时补一个，`t_ns` 取各文件最后一行的最大值。进程被杀时还在内存缓冲里的最后几 KB 会丢。格式和正常导出相同，读取方不用区分。
