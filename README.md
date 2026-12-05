# Nivea Ink

一台在 LILYGO T5-4.7-S3 H716 上运行的个人信息终端。ESP32-S3 配备 16 MiB Flash、8 MiB PSRAM、960×540 四位灰阶电子纸、GT911 触控和 PCF8563 RTC。Windows Bridge 汇总电脑端数据，设备负责校验、缓存、导航及页面显示。

| 目录 | 用途 |
| --- | --- |
| `firmware/nivea/src/` | 应用、导航、页面、显示、输入及同步 |
| `firmware/nivea/assets/` | 固件使用的字体和立绘资源 |
| `firmware/src/`、`firmware/boards/` | LILYGO 驱动及板卡定义 |
| `bridge/Bridge/` | Windows Bridge 源码及 V1.0 协议 |
| `docs/` | 基线、验收和发布索引 |

## 开发

固件使用 Windows PowerShell、PlatformIO、Espressif32 6.12.0 和 Arduino。输出目录使用新路径。Windows 主机测试从 Visual Studio x64 Native Tools 环境运行，Bridge 的 Python 依赖和启动方式见其 README。运行生产 Bridge 时使用现有配对和本机配置。

```powershell
./firmware/Build-H716.ps1 -Output ../h716-build-new
./firmware/nivea/checks/host.cmd ../nivea-host-new
```

[文档与验收索引](docs/README.md) · [运行状态与交接](docs/HANDOFF.md) · [发布件与校验](docs/RELEASES.md) · [Bridge README](bridge/Bridge/README.md)
