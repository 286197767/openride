# SF32LB52 资料索引

下载日期 2026-11-30。全部用 `curl -L` 取自思澈官方（downloads.sifli.com、OpenSiFli GitHub）或 LILYGO 官方 GitHub。PDF 均已核对文件头为 `%PDF`。调研结论见 [docs/research/sf32lb52.md](../../../docs/research/sf32lb52.md)。

`DL` = `https://downloads.sifli.com/docs`，`WIKI` = `https://raw.githubusercontent.com/OpenSiFli/SiFli-Wiki/main/source/zh_CN`，`SDK` = `https://raw.githubusercontent.com/OpenSiFli/SiFli-SDK/main`。

## 芯片文档（PDF）

| 文件 | 来源 URL | 版本 | 状态 |
|---|---|---|---|
| DS5201-SF32LB52x-Datasheet_V2.5.5_en.pdf | `DL/Datasheet/SF32LB52x/DS5201-SF32LB52x-Datasheet%20V2p5p5.pdf` | V2.5.5（2025-12-10） | 已下载。锂电版 520/523/525/527 规格书 |
| DS5201-SF32LB52x-Datasheet_V2.5.5_zh.pdf | `DL/Datasheet/SF32LB52x/DS5201-SF32LB52x-芯片技术规格书%20V2p5p5.pdf` | V2.5.5 | 已下载。中文版，pdftotext 抽字乱码，阅读用英文版 |
| DS5202-SF32LB52X-Datasheet_V0.2.6_en.pdf | `DL/Datasheet/SF32LB52X/DS5202-SF32LB52X-Datasheet%20V0p2p6.pdf` | V0.2.6（2025-12-12，草稿级） | 已下载。3.3 V/1.8 V 版 52B/D/E/G/J 规格书 |
| DS5202-SF32LB52X-Datasheet_V0.2.6_zh.pdf | `DL/Datasheet/SF32LB52X/DS5202-SF32LB52X-芯片技术规格书%20V0p2p6.pdf` | V0.2.6 | 已下载 |
| UM5201-SF32LB52x-UserManual_V0.8.8_en.pdf | `DL/user%20manual/SF32LB52x/UM5201-SF32LB52x-User%20Manual%20V0p8p8.pdf` | V0.8.8 | 已下载。技术参考手册，含外设寄存器 |
| UM5201-SF32LB52x-UserManual_V0.8.8_zh.pdf | `DL/user%20manual/SF32LB52x/UM5201-SF32LB52x-用户手册%20V0p8p8.pdf` | V0.8.8 | 已下载 |
| PB5201-SF32LB52x-ProductBrief_zh.pdf | `DL/Product%20Brief/SF32LB52x/PB5201-SF32LB52x-产品简介.pdf` | V0.9 | 已下载 |
| PB5202-SF32LB52X-ProductBrief_V0.1_zh.pdf | `DL/Product%20Brief/SF32LB52x/PB5202-SF32LB52X-产品简介%20V0p1.pdf` | V0.1 | 已下载 |
| DS5203-SF32LB52-MOD-1-Datasheet_V0.3_zh.pdf | `https://downloads.sifli.com/user%20manual/DS5203-SF32LB52-MOD-1技术规格书%20V0p3.pdf` | V0.3 | 已下载。官方模组规格书 |

## LILYGO T-Display SF32

| 文件 | 来源 URL | 版本 | 状态 |
|---|---|---|---|
| LILYGO_T-Display-SF32_V1.0_schematic.pdf | `https://raw.githubusercontent.com/Xinyuan-LilyGO/T-Display-SF32/master/hardware/T-Display%20SF32%20V1.0.PDF` | V1.0 | 已下载 |
| LILYGO_T-Display-SF32_powertest.pdf | `…/T-Display-SF32/master/lowpowertest/T-SF32-Display-powertest.pdf` | 2026-06-26 | 已下载。整板实测电流 |
| wiki/LILYGO_T-Display-SF32_readme_cn.md | `…/T-Display-SF32/master/readme_cn.md` | master（2026-11-30） | 已下载 |

## 官方 wiki 页面（wiki/）

| 文件 | 来源 URL | 版本 | 状态 |
|---|---|---|---|
| SF32LB520-3-5-7-HW-Application.md | `WIKI/hardware/SF32LB520-3-5-7-HW-Application.md` | main | 已下载。锂电版硬件设计指南 |
| SF32LB52B-E-G-J-HW-Application.md | `WIKI/hardware/SF32LB52B-E-G-J-HW-Application.md` | main | 已下载。3.3 V 版硬件设计指南 |
| SF32LB52x-SCH-design-guide.md、Electrical_Specification-A3/B3.md、SF32LB52-Overview-A3/B3.md | `WIKI/hardware/SF32LB52/…` | main | 已下载 |
| SF32LB52x-HW-Self-Check.md | `WIKI/self-check/SF32LB52x-HW-Self-Check.md` | main | 已下载。原理图自查表 |
| 芯片型号指南.md、模组型号指南.md | `WIKI/silicon/…` | main | 已下载。全系型号对照表 |
| low_power.md | `WIKI/faq/mcu/low_power.md` | main | 已下载。低功耗 FAQ |
| SF32LB52-DevKit-LCD.md、SF32LB52-DevKit-Nano.md、SF32LB52-黄山派.md、SF32LB52-DevKit-ULP.md | `WIKI/board/sf32lb52x/…` | main | 已下载。开发板用户指南（ULP 页官方写「暂无」） |

## SDK 文档与例程说明（sdk/）

| 文件 | 来源 URL | 状态 |
|---|---|---|
| app_note_low_power.md | `SDK/docs/source/zh_CN/app_note/low_power.md` | 已下载。低功耗开发指南 |
| drivers_epic.md、hal_epic.md、hal_ezip.md | `SDK/docs/source/zh_CN/{drivers,hal}/…` | 已下载。ePicasso 能力与限制表 |
| drivers_lcd.md、hal_lcdc.md | `SDK/docs/source/zh_CN/{drivers,hal}/…` | 已下载 |
| drivers_usbd.md、drivers_sdio.md、hal_pmu.md | `SDK/docs/source/zh_CN/…` | 已下载 |
| example_cherryusb_device_msc_sdcard_disk_README.md | `SDK/example/cherryusb/device/msc/sdcard_disk/README.md` | 已下载。USB MSC 例程 |
| example_ble_multi_connection_README.md、example_ble_central_and_peripheral_README.md、example_pm_ble_README.md | `SDK/example/…` | 已下载 |
| example_hal_epic_README.md、example_hal_jpegd_README.md、example_jpeg_dec_README.md | `SDK/example/…` | 已下载 |
| LICENSE、README.md | `SDK/LICENSE`、`SDK/README.md` | 已下载。Apache-2.0 |
| rtthread_dfs_Kconfig.txt | `SDK/rtos/rtthread/components/dfs/Kconfig` | 已下载。FatFs/exFAT 选项 |
| SiFli-Bluetooth_Kconfig.txt | `https://raw.githubusercontent.com/OpenSiFli/SiFli-Bluetooth/main/Kconfig` | 已下载。BLE profile 清单 |

## 官方功耗实测报告（rpt5202/）

| 文件 | 来源 URL | 状态 |
|---|---|---|
| brief_introduction.md、ble_result.md、ble_connect.md、ble_adv.md、bt_result.md、coremark_result.md、test_environment_measurement_method.md | `https://raw.githubusercontent.com/OpenSiFli/rpt5202_sf32lb52x-low-power-measurement-report/main/source/zh_CN/…` | 已下载 |

## 没下载的

| 资料 | 来源 | 原因 |
|---|---|---|
| SF32LB52-DevKit-LCD 原理图 | `https://downloads.sifli.com/hardware/files/documentation/SF32LB52-DevKit-LCD_V1.2.0.zip` | 只有 zip，按规定不下 |
| SF32LB52-MOD-1 原理图 | `…/SF32LB52-MOD-1-V1.0.0.zip` | 只有 zip |
| SF32LB52-DevKit-Nano 原理图 | `…/SF32LB52-DevKit-Nano_V1.0.0.zip` | 只有 zip |
| 黄山派原理图 | `…/ProPrj_立创·黄山派SF32LB52开发板V1.2(…).epro` | 嘉立创 EDA 工程文件，不是 PDF |
| 开发板淘宝/天猫价格 | sifli.taobao.com | 需登录，没有绕过 |
