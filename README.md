# openride

开源自行车码表。手机 App 用高德或 OSM 算路、出底图，通过 BLE 推给码表。码表负责定位、传感器、显示和记录，数据插电脑即可导出，供任何 agent 分析。

当前阶段：设计文档；安卓 App 已有录骑行数据和协议层（`android/`，构建方法见 [ANDROID.md 第 17 节](docs/ANDROID.md#17-构建与-ci)）。

- [架构与文档地图](docs/ARCHITECTURE.md)
- [路线图](docs/ROADMAP.md)
- [设计](docs/DESIGN.md)、[码表界面](docs/design/ui.md)
- [BLE 协议](docs/PROTOCOL.md)、[矢量地图格式](docs/MAPFORMAT.md)
- [固件](docs/FIRMWARE.md)、[安卓 App](docs/ANDROID.md)
- [硬件原型](docs/PROTOTYPE.md)、[物料清单](docs/BOM.md)

许可证：软件 Apache-2.0，硬件 CERN-OHL-P（待加 LICENSE 文件）。
