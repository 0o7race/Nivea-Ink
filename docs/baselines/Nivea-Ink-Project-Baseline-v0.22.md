# Nivea Ink 项目基线 V0.22 · M6.1

2026-12-02。继承 V0.21 的 M5.3 核心 H716 实机验收及 Bridge 0.1.2 Windows 修复版联动结果。M5.3 继续作为已知可用回退版本。

## M6.1 软件候选 PASS

- 十三页导航为 WORK 四页、LIFE 四页和 SYSTEM 五页。新增 GITHUB、NEWS，移除 COLLECTION，保留 TODAY 的时间、天气与日程。保留 IO21、GT911 及已有呈现结构。NEWS 为未配置入口，RSS 待开发。
- Bridge 0.1.3 扩展 V1 的 github.repositories。本人拥有的公开仓库可按活动自动选取或由电脑端指定。包括公开库存计数、Stars、Forks、仓库简介、语言、活动时间、可用的提交标题及正式 Release。公开示例端到端验证通过；个人账号未接入。可选 GitHub Token 留在电脑端，私有仓库留待独立设计。
- DEVICE 增加 SPIFFS 实际分区与挂载结果诊断，NVS fallback 提供 free entries。新模块 SPIFFS 双副本逻辑上限 32,792 B；进入 NVS fallback 时 GitHub 为 RAM only。原挂载失败的板上详细原因待采。保持五分钟写入节流。
- Bridge 最终 ZIP 30/30，协议 64/64（保留原 55），设备接收 R01–R20，十三页原寸主机、Chromium、显示和队列故障、缓存及 GitHub 兼容性通过。实际可信热点不在当前网络，正向新版本实机 LAN 联调待现场。Usage 按严格模式保留 no_data，四语图集覆盖及 UTC+8 显示沿用 M5.3。
- M6.1 应用 BIN 3,053,328 B，SHA-256 `353990830ece4dbfd625b74c3d39570c468f92b6a3af5b2ba83b218bff21146b`。Flash链接 3,052,957 / 6,553,600 B，静态 RAM 60,500 / 327,680 B。Bootloader 和分区表与 M5.3 相同。

## H716 实机 PENDING

核对当前分区及 SPIFFS 挂载时的返回路径、已有配对的现场 LAN 恢复、个人公开仓库、十三页触控及新模块掉电缓存。发布目录为工作区 `outputs/M6.1-2026-12-02`，内含构建和回归证据、资源预算、散列及实机清单。
