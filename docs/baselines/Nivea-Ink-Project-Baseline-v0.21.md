# Nivea Ink 项目基线 V0.21 · M5.3 核心实机验收与 M6 交接

**日期：2026-12-02**  
**性质：增量基线；承接 V0.18、V0.19、V0.20，不覆盖历史记录或发布包。**

## 1. 阶段结论

**M5.3 核心 H716 实机功能与常规可靠性验收 PASS；Bridge 0.1.2 Windows 修复版现场联动 PASS。允许进入 M6 功能开发。**

本结论不代表 M5 全部边界条件关闭。Usage 真实统计、SPIFFS 主缓存路径、五分钟写入窗口前后对照、持续运行及极端显示故障电气行为仍有未验收项。

M5.3 为当前已通过核心板测的功能开发基准。M5.2 及其他历史恢复包继续保留。

## 2. 发布身份与部署结果

### 2.1 H716 固件（继承 V0.17 / V0.18）

- 硬件：LILYGO T5-4.7-S3 H716，PCB V2.4，ESP32-S3 N16R8。
- 应用：`H716-M5.3-app.bin`，3,045,552 B。
- SHA-256：`40dcc383a1303208bfc6278160f31ec8cec06f89c43a1c9042b3e3c70c8c1285`。
- 仅写入 app0 `0x10000`，烧录数据哈希验证通过；不修改分区表及 Bootloader。
- 设备状态页实测版本：Nivea Ink V0.1 / M5.3。
- 960×540，4-bit 灰阶画布；原 IO21 / GT911 导航保持。

### 2.2 Bridge 0.1.2 Windows 修复版（继承 V0.19，新增现场验收）

- ZIP：`Nivea-Bridge-0.1.2-Windows-Fix.zip`，74,144 B。
- SHA-256：`1a2b9452229a1d9ddafa21173161899df750e92bef53005ad1668254077c6ea3`。
- 发布目录：`outputs/Bridge-0.1.2-Windows-Fix-2026-12-02`。
- 本机独立解包目录：`work/Bridge-0.1.2-Windows-Fix/Bridge`。
- 发布包 SHA-256 核验和解压成功；原 Python 环境、DPAPI 配对材料和本机 settings.json 均复用。
- 新版 `Start-NiveaBridge.ps1 -CheckOnly` 实测通过，无需此前的手工 GUID/CLI 补丁。
- 正式启动成功：`Nivea Bridge 0.1.2 | live | http://10.78.166.26:8765/`。该地址为本轮实际热点地址，不作为其他部署环境的固定地址。
- `/api/v1/health` 与 `/api/v1/snapshot` 真实 Bearer 鉴权通过，H716 保持 `Paired`。
- 原配对关系未更换，未重新烧录固件。
- V0.19 主机 24/24 Bridge 测试、55/55 协议样本和 Windows PowerShell 5.1 实际环境验收继续有效。

**Bridge Windows 修复版常规部署和 H716 现场联动：PASS。**

### 2.3 真实快照证据

2026-12-02 本机修复版 Bridge 实测：

| 模块 | 状态 | 最后更新时间（UTC） |
|---|---|---|
| codex.quota | live | 2026-12-02T10:08:49.962+00:00 |
| codex.feed | live | 2026-12-02T10:10:57.814+00:00 |
| music.current | live | 2026-12-02T10:10:43.398+00:00 |
| codex.usage | no_data | — |
| music.phone | no_data | — |
| weather.current | no_data | — |
| calendar.today | no_data | — |

Usage 当前仍为严格模式 `assumeMissingZero = false`。上游完整日桶与权威统计时区尚未确认；未知值不得视为零。设备显示采用 UTC+8，与 Usage 的统计日边界分开。

## 3. M5.3 实机验收新增证据

- 用户逐页巡检当前固件全部十二个页面，报告导航、页面加载、物理刷新及显示正常。
- 用户再次确认中英日法四语言音乐文本显示正常；继承 V0.18 四语言实机抽测记录。
- 停止 Bridge、保持板上供电和 Wi-Fi 后，OVERVIEW 实拍显示：
  - 五小时额度 98.0%，每周额度 84.0%；
  - 最近 Codex 消息 `Codex task finished`；
  - 曲名 `Beautiful Journey`；
  - `Quota cache / Usage no_data / Feed cache / Music cache`，显示时间 12-02 18:15。
- 用户按指导完成 Bridge 停止状态下断电、恢复供电及页面重绘检查，反馈正常。记录为常规断电缓存恢复 PASS；没有独立测量缓存写入窗口或验证特定缓存序号。
- 重启正式修复版 Bridge 后，用户反馈“一切正常”，记录为常规自动恢复联动 PASS。
- 本轮的离线测试为停止电脑端服务，不等同于独立关闭 Wi-Fi 热点后的重连测试。

## 4. 板上运行时资源实测

证据：用户提供的 SYSTEM / DEVICE 实机照片，屏幕时钟 18:21（2026-12-02，UTC+8），固件 Nivea Ink V0.1 / M5.3，SYSTEM 01/05。

| 指标 | 实测 B | 换算值 |
|---|---:|---:|
| 内部 Heap 当前剩余 | 201232 | 196.52 KiB |
| 内部 Heap 历史最低剩余 | 182996 | 178.71 KiB |
| 内部 Heap 最大连续块 | 188404 | 183.99 KiB |
| PSRAM 当前剩余 | 7883619 | 7.52 MiB |
| PSRAM 历史最低剩余 | 7708971 | 7.35 MiB |
| PSRAM 最大连续块 | 7602164 | 7.25 MiB |

以标称 8 MiB PSRAM 计算，当前剩余约 94.0%。实际可分配总量可能低于标称物理容量，因此不能将差额直接当成精确的应用内存占用。

解释：本次快照显示可用内存和连续块余量较大，足以支持下一步功能开发的资源评估。历史最低值只代表当前启动周期内的观察，不证明长时间无泄漏，也不替代新增功能后的压力测试。最大连续块为当前值，非历史最小值。队列和显示异常计数不在此次 DEVICE 照片中，尚未记录。

### 4.1 重要发现：缓存当前使用 NVS fallback

DEVICE 页明确显示 `Cache storage: NVS fallback`。

- 当前板上实际使用 NVS 回退缓存路径；常规离线及断电恢复测试正常。
- 不能据此宣称 SPIFFS 主缓存路径可用。回退根因（挂载、分区识别、初始化状态或其他逻辑）未确认。
- 继承 M5 既有保护原则：不自动格式化 SPIFFS，不擦除 NVS，不破坏配对材料、已存缓存和历史恢复能力。
- M6 新增 GitHub、新闻等列表数据前，应检查真实存储后端、容量、写入节流和缓存上限；资源较大的角色素材独立评估 TF 卡等资源管理方案。
- 先做源码检查与只读诊断，确认原因后再决定是否需要独立修复。不要直接以格式化作为排查步骤。

## 5. 验收矩阵

| 项目 | 状态 | 边界 |
|---|---|---|
| M5.3 主机软件候选 | PASS | 继承 V0.17 |
| 应用烧录与启动 | PASS | 继承 V0.18 |
| Bridge 修复版发布/主机/Windows | PASS | 继承 V0.19 |
| Bridge 修复版真实部署与配对 | PASS | 本轮 |
| Quota / Feed / Music 联动 | PASS | 真实快照及用户检查 |
| 十二页导航与物理刷新 | PASS | 用户逐页检查 |
| 中英日法字体实机抽测 | PASS | 既有及本轮抽测范围 |
| UTC+8 显示 | PASS | V0.18 与本轮照片 |
| Bridge 停止后的运行时缓存 | PASS | 实机 cache 状态 |
| 常规断电恢复与重新联动 | PASS | 用户实测 |
| Heap / PSRAM 板上诊断 | 已采样 | 当前启动周期，见第 4 节 |
| 仅 Wi-Fi 断开及恢复 | PENDING | 独立于停止 Bridge |
| 写入窗口前后对照 | PENDING | 不将普通重启当作边界专项测试 |
| SPIFFS 主缓存路径 | PENDING | 已观察 NVS fallback，根因待查 |
| 队列及显示异常计数 | PENDING | 尚无本轮板上读数 |
| 长时间运行/内存趋势 | PENDING | 后续正常使用持续观察 |
| 极端显示故障实机电气行为 | BLOCKED / PENDING | 需独立安全方案，不主动故障注入 |
| Codex Usage | PENDING | 真实缺桶与日桶时区待确认 |
| 天气、日程、手机音乐 | 待实现/联调 | 当前 no_data，非本轮 Bridge 回归失败 |

## 6. M6 产品交接（继承 V0.20）

核心目标：优先完成功能和系统，再统一进行美术优化；不扩展 SYSTEM 管理职责；不开发便签或高频连续动画。

- WORK：OVERVIEW、CODEX FEED、MUSIC，新增 GITHUB 仓库信息。
- LIFE：保留既有 TODAY（时间、天气、今日安排），NIVEA 低频动作/表情、FOCUS 番茄钟与日程/闹钟视觉提醒；新增 NEWS，原 COLLECTION 取消。
- SYSTEM：DEVICE、CONNECTIONS、HARDWARE、DISPLAY、MAINTENANCE，维持原功能范围。

**文档一致性说明：** V0.20 的 LIFE 表未列 TODAY，但用户没有决定删除该页面，V0.13 原职责仍应继承。按当前理解，新增 GITHUB 和 NEWS、移除 COLLECTION 后，共 13 个二级页面（WORK 4、LIFE 4、SYSTEM 5）。这是基于保留原功能的规划推导，尚未实施；不改变当前 M5.3 十二页固件。M6 实施时核对最终导航与页面职责，TODAY 与 FOCUS 共用日程数据链路，避免重复接入。

## 7. 下一轮建议（待实施，不是已完成事实）

推荐进入 M6.1：导航调整 + GITHUB 首版 + 存储后端专项检查。

- 先核查 NVS fallback 根因、容量、写入频率和失败恢复；新增列表数据缓存前明确边界。若存在局部阻塞，不妨碍独立的协议/Bridge/主机渲染工作继续推进。
- 在原架构上移除 COLLECTION、添加 WORK/GITHUB 和 LIFE/NEWS 路由（NEWS 可先保留明确未配置状态），保留 TODAY 与 SYSTEM。
- GITHUB 首版以个人仓库概览及近期活动为主；仓库选择、私有仓库授权与详细字段遵循 V0.20 的待决策边界。
- 外部数据采集由 Bridge 完成；协议新增模块须考虑旧版本兼容、缺失数据、过期、断线和大小上限。
- 后续完成 NEWS RSS、真实天气和日程、手机数据接入、FOCUS 与 NIVEA，按依赖拆分任务，不遗漏 V0.13/V0.20 已确定的功能。
- 完成资源/离线能力与整体功能后才进入美术专项。
- 长期稳定性、Usage 及缓存边界测试作为独立待办；不重复已通过的常规测试，也不以未实测结果冒充 PASS。

建议 Codex 配置：M6.1 若一次完成协议、Bridge、固件和测试，Sol / High；仅存储只读诊断或单一小改动可用 Sol / Medium。此处是执行建议，不是新的模型要求。

**V0.21 结论：核心实机基础验收结束，进入功能扩展阶段；不掩盖 NVS 回退、Usage 和长期可靠性未完成事项。**
