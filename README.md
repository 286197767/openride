# openride

开源自行车码表。手机 App 用高德或 OSM 算路、出底图，通过 BLE 推给码表。码表负责定位、传感器、显示和记录，数据插电脑即可导出，供任何 agent 分析。

当前阶段：固件骨架（`firmware/`）只验证了编译和 PC 上的测试，还没上板。构建设备镜像见[固件](docs/FIRMWARE.md) 1.2 节，PC 上的测试见 16 节，模拟器和画面查看程序见 5.6 节。安卓 App 已有录骑行数据、协议层、码表设置页和导航语音管线，没有开发板时可连 debug 包里的演示码表（`android/`，构建方法见 [ANDROID.md 第 17 节](docs/ANDROID.md#17-构建与-ci)）。

- [架构与文档地图](docs/ARCHITECTURE.md)
- [路线图](docs/ROADMAP.md)
- [设计](docs/DESIGN.md)、[码表界面](docs/design/ui.md)
- [BLE 协议](docs/PROTOCOL.md)、[矢量地图格式](docs/MAPFORMAT.md)
- [固件](docs/FIRMWARE.md)、[安卓 App](docs/ANDROID.md)
- [硬件原型](docs/PROTOTYPE.md)、[物料清单](docs/BOM.md)

许可证：软件 Apache-2.0，硬件 CERN-OHL-P（待加 LICENSE 文件）。
