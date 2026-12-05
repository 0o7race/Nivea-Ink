# Nivea Ink 项目增量基线 V0.23 · Codex Next Reset

2026-12-02。继承 V0.22、M6.1 十三页产品结构、Bridge 0.1.4 Windows TLS 修复和 M6.1.1 SPIFFS 首次初始化候选。

- **现场进度**　按用户本轮提供的现场结果，H716 已能展示 GitHub 公开仓库列表和详情。M6.1.1 的首次初始化、第二次启动与真实 SPIFFS 离线恢复仍待现场验收。
- **来源已验证**　真实 Codex App Server 的 300 分钟窗口包含整数 resetsAt。Bridge 0.1.4 将 Unix 秒等值转换为 V1 data.fiveHour.resetAt 的 UTC 时间。原有 Bridge、配对和 V1 线上格式沿用原版本。
- **M6.1.2 软件候选 PASS**　OVERVIEW 展示 UTC+8 下次重置与分钟倒计时；可用离线快照标 CACHED，失效或过期隐藏读数，归零等待真实额度包。额度及 Token 主显示区保留原布局。
- **真实数据联调 PASS（Windows 与固件主机接收器）**　实际账户读数经已鉴权的 Snapshot 和 quota 接口验证，新旧接收器均接受。Python/C++ 协议各 64/64，接收场景 R01–R20、Bridge 33/33、13 页渲染及专项边界测试通过。
- **H716 实机 PENDING**　新面板实屏、实际离线倒计时及物理断电恢复待验证。主机分别验证了 SPIFFS 和 NVS 格式的重启恢复。
- **交付**　独立目录 outputs/M6.1.2-Next-Reset。应用 BIN 为 3,047,920 B，SHA-256 为 `5badf1219318107cc6789b639eb2d74f57553b20285cfb60cbd6cefcd48cfe99`。静态 RAM 为 60,532 B，链接 Flash 为 3,047,561 B。分区表、Bootloader 与 M6.1.1 一致。
