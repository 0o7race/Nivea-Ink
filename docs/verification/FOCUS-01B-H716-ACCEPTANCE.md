# FOCUS-01B · H716 实机验收归档

日期 2026-12-05，北京时间。**FOCUS-01B 实机验收完成（用户确认）。**

- **写入与启动 PASS。** H716 的 app0 0x10000 已写入 FOCUS-01B。完整回读 3,106,096 B 与发布 BIN 一致。复位后的串口日志记录了 Overview 刷新与 Bridge 配对状态。
- **FOCUS 实机验收 PASS。** 结项依据为本轮用户确认。原刷写报告的实屏 PENDING 反映采集当时的状态。逐项实屏记录、实机故障注入、断电场景和长期运行测量未随本轮确认提供，继续按各自证据记录。
- **软件证据。** 专项单测、应用主机回归、NVS 恢复测试和 H716 clean build 已通过，归档保留原始日志。

| 范围 | 归档文件 |
| --- | --- |
| 刷写前检查 | [预检报告](preflight/FOCUS-01B-PREFLIGHT.md) · [设备读回](preflight/device-readback.log) · [文件校验](preflight/materials.log) |
| 刷写与启动 | [刷写时点报告](flash/FOCUS-01B-FLASH-RESULT.md) · [完整刷写日志](flash/flash.log) · [启动串口日志](flash/startup-serial.log) |
| 软件与构建 | [候选验收报告](software/FOCUS-01B-Verification.md) · [NVS 专项](software/FOCUS-01B-NVS-Recovery.md) · [单测](software/unit.log) · [主机验收](software/host.log) · [定向回归](software/regression.log) · [构建](software/build-release.log) |
| 归档校验 | [SHA-256 清单](SHA256SUMS.txt) |

原始文件继续留在 FOCUS-01B、FOCUS-01B-Preflight 和 FOCUS-01B-Flash 发布目录，用于复核旧报告中的链接及清单。
