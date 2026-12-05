# NIVEA-02 · H716 刷写与启动验证

2026-12-05 · app0 写入 PASS · 完整读回 PASS · 应用启动及 Bridge 配对 PASS

| 检查 | 结果 |
| --- | --- |
| 候选完整性 | 3,271,728 B。实算 SHA-256 `07a974a850e96574408f84a59971d5cff5b902d460e877979ff3c379aa6fa925` 与发布清单一致，且与源码 ZIP 解包构建的镜像逐字节相同。 |
| COM4 和回退 | COM4 独占打开通过。FOCUS-01B 应用镜像结构有效，SHA-256 `edc002cee79b68f6bcbcc383254114afbebfd5716c49a1aca1e2349082ee96ab`。实机原 app0 全槽摘要与完整回退备份一致。 |
| 写入 | ESP32-S3 H716，仅写一次当前选中的 app0，起点 `0x10000`。工具记录操作扇区 `0x10000–0x32EFFF`，写入哈希校验通过。 |
| 完整读回 | 独立重连 ROM 后读回 3,271,728 B，逐字节与发布 BIN 一致，SHA-256 与发布清单一致。全 app0 摘要也匹配候选、擦除态填充及原有槽尾。 |
| 启动 | 北京时间 18:03:43 串口收到 `SPI_FAST_FLASH_BOOT`，随后显示缓冲分配通过、RTC 与 GT911 就绪，18:03:47 记录 `[PAGE] Overview / refresh 1`。 |
| Bridge | 18:03:50 收到 `[BRIDGE] Paired`。验证完成后释放 COM4。 |

刷写前后读取的 Bootloader、分区表和 OTA 元数据一致。未执行整片擦除，未向 NVS、SPIFFS、app1、eFuse 或其他保护区域发出写入或擦除命令。此报告记录串口启动及配对证据，四图轮换与页面实屏观察仍待单独验收。

[刷写前核验](before.log) · [刷写日志](flash.log) · [独立读回核验](after.log) · [启动日志](startup.log) · [完整应用读回 BIN](H716-NIVEA-02-app-readback.bin) · [本轮 SHA-256](SHA256SUMS.txt)
